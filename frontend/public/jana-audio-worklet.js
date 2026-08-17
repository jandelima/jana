class JanaCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Int16Array(2048);
    this.offset = 0;
  }

  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    for (let index = 0; index < channel.length; index += 1) {
      const sample = Math.max(-1, Math.min(1, channel[index]));
      this.buffer[this.offset] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
      this.offset += 1;
      if (this.offset === this.buffer.length) {
        const packet = this.buffer.buffer;
        this.port.postMessage(packet, [packet]);
        this.buffer = new Int16Array(2048);
        this.offset = 0;
      }
    }
    return true;
  }
}

class JanaPlaybackProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.queue = [];
    this.current = null;
    this.offset = 0;
    this.ending = false;
    this.reported = false;
    this.port.onmessage = (event) => {
      if (event.data?.type === "clear") {
        this.queue = [];
        this.current = null;
        this.offset = 0;
        this.ending = false;
        this.reported = false;
      } else if (event.data?.type === "end") {
        this.ending = true;
      } else if (event.data instanceof ArrayBuffer) {
        this.queue.push(new Int16Array(event.data));
        this.reported = false;
      }
    };
  }

  process(_inputs, outputs) {
    const output = outputs[0]?.[0];
    if (!output) return true;
    output.fill(0);
    let target = 0;
    while (target < output.length) {
      if (!this.current || this.offset >= this.current.length) {
        this.current = this.queue.shift() ?? null;
        this.offset = 0;
        if (!this.current) break;
      }
      const count = Math.min(output.length - target, this.current.length - this.offset);
      for (let index = 0; index < count; index += 1) {
        output[target + index] = this.current[this.offset + index] / 0x8000;
      }
      target += count;
      this.offset += count;
    }
    if (this.ending && !this.current && this.queue.length === 0 && !this.reported) {
      this.reported = true;
      this.port.postMessage({ type: "drained" });
    }
    return true;
  }
}

registerProcessor("jana-capture", JanaCaptureProcessor);
registerProcessor("jana-playback", JanaPlaybackProcessor);
