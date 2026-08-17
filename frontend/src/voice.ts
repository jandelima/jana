import type { Interaction } from "./types";

export type VoicePhase = "idle" | "listening" | "processing" | "speaking";

type VoiceCallbacks = {
  phase: (phase: VoicePhase) => void;
  interaction: (interaction: Interaction) => void;
  error: (message: string) => void;
};

export class BrowserVoiceSession {
  private socket: WebSocket | null = null;
  private media: MediaStream | null = null;
  private inputContext: AudioContext | null = null;
  private outputContext: AudioContext | null = null;
  private captureNode: AudioWorkletNode | null = null;
  private playbackNode: AudioWorkletNode | null = null;
  private turnId = crypto.randomUUID();
  private heardSpeech = false;
  private quietSince = 0;
  private stopped = false;
  private maximumTimer = 0;
  private pendingAudio: ArrayBuffer[] = [];
  private outputStarting: Promise<void> | null = null;

  constructor(private callbacks: VoiceCallbacks) {}

  async start() {
    this.media = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    this.inputContext = new AudioContext();
    await this.inputContext.audioWorklet.addModule("/jana-audio-worklet.js");
    await this.startOutput(24_000);
    await this.outputContext?.resume();
    await this.connectSocket();

    const source = this.inputContext.createMediaStreamSource(this.media);
    const silent = this.inputContext.createGain();
    silent.gain.value = 0;
    this.captureNode = new AudioWorkletNode(this.inputContext, "jana-capture");
    this.captureNode.port.onmessage = (event: MessageEvent<ArrayBuffer>) => {
      if (this.stopped || !this.socket || this.socket.readyState !== WebSocket.OPEN) return;
      this.socket.send(event.data);
      this.observeVolume(new Int16Array(event.data));
    };
    source.connect(this.captureNode).connect(silent).connect(this.inputContext.destination);
    this.socket?.send(JSON.stringify({
      type: "start_turn",
      turn_id: this.turnId,
      sample_rate: this.inputContext.sampleRate,
      channels: 1,
    }));
    this.maximumTimer = window.setTimeout(() => this.finish(), 45_000);
    this.callbacks.phase("listening");
  }

  finish() {
    if (this.stopped) return;
    this.stopped = true;
    window.clearTimeout(this.maximumTimer);
    this.stopCapture();
    this.socket?.send(JSON.stringify({ type: "end_turn", turn_id: this.turnId }));
    this.callbacks.phase("processing");
  }

  interrupt() {
    this.stopped = true;
    this.stopCapture();
    this.playbackNode?.port.postMessage({ type: "clear" });
    this.socket?.send(JSON.stringify({ type: "interrupt", turn_id: this.turnId }));
    this.callbacks.phase("idle");
    this.closeSoon();
  }

  dispose() {
    window.clearTimeout(this.maximumTimer);
    this.stopCapture();
    this.playbackNode?.port.postMessage({ type: "clear" });
    this.socket?.close();
    this.socket = null;
    void this.outputContext?.close();
    this.outputContext = null;
  }

  private async connectSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(`${protocol}//${window.location.host}/api/voice/session`);
    socket.binaryType = "arraybuffer";
    this.socket = socket;
    await new Promise<void>((resolve, reject) => {
      const opened = () => { cleanup(); resolve(); };
      const failed = () => { cleanup(); reject(new Error("Não consegui abrir a sessão de voz.")); };
      const cleanup = () => { socket.removeEventListener("open", opened); socket.removeEventListener("error", failed); };
      socket.addEventListener("open", opened);
      socket.addEventListener("error", failed);
    });
    socket.onmessage = (event) => void this.receive(event);
    socket.onerror = () => this.callbacks.error("A conexão de voz foi interrompida.");
  }

  private async receive(event: MessageEvent) {
    if (event.data instanceof ArrayBuffer) {
      if (!this.playbackNode) this.pendingAudio.push(event.data);
      else this.playbackNode.port.postMessage(event.data, [event.data]);
      return;
    }
    const message = JSON.parse(String(event.data));
    if (message.type === "transcript_final" || message.type === "thinking") {
      this.callbacks.phase("processing");
    } else if (message.type === "response_ready") {
      this.callbacks.interaction(message.interaction as Interaction);
    } else if (message.type === "audio_start") {
      this.callbacks.phase("speaking");
      this.outputStarting = this.startOutput(Number(message.sample_rate) || 24_000);
      await this.outputStarting;
    } else if (message.type === "audio_end") {
      if (this.outputStarting) await this.outputStarting;
      this.playbackNode?.port.postMessage({ type: "end" });
    } else if (message.type === "error") {
      this.callbacks.error(message.message || "A voz da Jana encontrou um problema.");
      this.callbacks.phase("idle");
      this.closeSoon();
    }
  }

  private async startOutput(sampleRate: number) {
    if (this.outputContext) return;
    this.outputContext = new AudioContext({ sampleRate });
    await this.outputContext.audioWorklet.addModule("/jana-audio-worklet.js");
    this.playbackNode = new AudioWorkletNode(this.outputContext, "jana-playback", {
      outputChannelCount: [1],
    });
    this.playbackNode.port.onmessage = (event) => {
      if (event.data?.type === "drained") {
        this.callbacks.phase("idle");
        this.closeSoon();
      }
    };
    this.playbackNode.connect(this.outputContext.destination);
    for (const chunk of this.pendingAudio.splice(0)) {
      this.playbackNode.port.postMessage(chunk, [chunk]);
    }
  }

  private observeVolume(samples: Int16Array) {
    let energy = 0;
    for (const sample of samples) energy += (sample / 0x8000) ** 2;
    const volume = Math.sqrt(energy / samples.length);
    if (volume > 0.025) {
      this.heardSpeech = true;
      this.quietSince = 0;
    } else if (this.heardSpeech) {
      this.quietSince ||= performance.now();
      if (performance.now() - this.quietSince > 900) this.finish();
    }
  }

  private stopCapture() {
    this.captureNode?.disconnect();
    this.captureNode = null;
    this.media?.getTracks().forEach((track) => track.stop());
    this.media = null;
    void this.inputContext?.close();
    this.inputContext = null;
  }

  private closeSoon() {
    window.setTimeout(() => this.dispose(), 150);
  }
}
