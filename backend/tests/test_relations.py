"""Arestas de contexto: substituição das chaves estrangeiras mutuamente exclusivas.

O que estes testes protegem é a promessa da seção 6.11 — um registro pode
pertencer a vários contextos ao mesmo tempo — e a da seção 6.8, que exige
preservar como a Jana chegou a uma vinculação automática.
"""

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from jana.migrations_runner import apply_migrations
from jana.models import ContextLink, Objective, ProgressEntry, Project, Task
from jana.relations import LINKABLE, detach, link, links_for_sources, sources_for_target
from jana.schemas import InterpretationPlan, ProposedAction


def _engine(tmp_path, name="rel.db"):
    engine = create_engine(f"sqlite:///{tmp_path / name}")
    apply_migrations(engine)
    return engine


def _stamps():
    now = datetime.now(UTC)
    return {"created_at": now, "updated_at": now}


def test_one_entry_can_belong_to_several_contexts(tmp_path):
    """O ponto inteiro da mudança: antes isto era impossível."""
    engine = _engine(tmp_path)
    with Session(engine) as session:
        task = Task(id="t1", title="Revisar artigo", status="pending", **_stamps())
        project = Project(id="p1", name="Laboratório", status="active", **_stamps())
        objective = Objective(id="o1", title="Publicar paper", status="active", **_stamps())
        entry = ProgressEntry(id="g1", content="Li dois papers", created_at=datetime.now(UTC))
        session.add_all([task, project, objective, entry])
        session.flush()

        for target in (task, project, objective):
            link(
                session,
                source_type="progress_entries",
                source_id=entry.id,
                target=target,
                role="progress_of",
            )
        session.commit()

        grouped = links_for_sources(session, "progress_entries", ["g1"])
        assert {edge.target_type for edge in grouped["g1"]} == {
            "tasks",
            "projects",
            "objectives",
        }
        assert len(sources_for_target(session, project)) == 1


def test_edges_are_deduplicated(tmp_path):
    engine = _engine(tmp_path)
    with Session(engine) as session:
        project = Project(id="p1", name="Lab", status="active", **_stamps())
        entry = ProgressEntry(id="g1", content="algo", created_at=datetime.now(UTC))
        session.add_all([project, entry])
        session.flush()

        first = link(session, source_type="progress_entries", source_id="g1", target=project)
        second = link(session, source_type="progress_entries", source_id="g1", target=project)
        session.commit()

        assert first.id == second.id
        assert session.scalar(sa.select(sa.func.count()).select_from(ContextLink)) == 1


def test_unknown_target_is_refused(tmp_path):
    """A integridade do alvo polimórfico é responsabilidade da aplicação."""
    engine = _engine(tmp_path)
    with Session(engine) as session:
        entry = ProgressEntry(id="g1", content="algo", created_at=datetime.now(UTC))
        session.add(entry)
        session.flush()
        assert link(
            session, source_type="progress_entries", source_id="g1", target=entry
        ) is None
        assert "progress_entries" not in LINKABLE


def test_detach_removes_orphan_edges(tmp_path):
    engine = _engine(tmp_path)
    with Session(engine) as session:
        project = Project(id="p1", name="Lab", status="active", **_stamps())
        entry = ProgressEntry(id="g1", content="algo", created_at=datetime.now(UTC))
        session.add_all([project, entry])
        session.flush()
        link(session, source_type="progress_entries", source_id="g1", target=project)
        session.commit()

        detach(session, "progress_entries", "g1")
        session.commit()
        assert session.scalar(sa.select(sa.func.count()).select_from(ContextLink)) == 0


def test_progress_action_records_how_it_was_linked(authenticated_client):
    """Seção 6.8: a justificativa da vinculação automática tem de sobreviver."""
    plan = InterpretationPlan(
        reply="Anotei.",
        actions=[
            ProposedAction(kind="create_project", title="Laboratório", confidence=0.9),
            ProposedAction(
                kind="add_progress",
                content="Descartei a abordagem A.",
                target_hint="Laboratório",
                confidence=0.8,
            ),
        ],
    )
    client = authenticated_client(plan)
    response = client.post("/api/interactions", json={"text": "oi", "modality": "text"})
    assert response.status_code == 200

    progress = client.get("/api/progress").json()
    assert len(progress) == 1
    contexts = progress[0]["contexts"]
    assert len(contexts) == 1
    assert contexts[0]["type"] == "projects"
    assert contexts[0]["role"] == "progress_of"
    assert contexts[0]["origin"] == "ai_resolved"
    assert "Laboratório" in contexts[0]["rationale"]
    assert contexts[0]["confidence"] == 0.8


def test_undoing_progress_also_removes_its_edges(authenticated_client):
    plan = InterpretationPlan(
        reply="Anotei.",
        actions=[
            ProposedAction(kind="create_project", title="Lab", confidence=0.9),
            ProposedAction(
                kind="add_progress", content="algo", target_hint="Lab", confidence=0.8
            ),
        ],
    )
    client = authenticated_client(plan)
    response = client.post("/api/interactions", json={"text": "oi", "modality": "text"}).json()
    progress_action = next(a for a in response["actions"] if a["kind"] == "add_progress")

    assert client.post(f"/api/actions/{progress_action['id']}/undo").status_code == 200
    assert client.get("/api/progress").json() == []
