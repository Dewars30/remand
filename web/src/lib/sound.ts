/**
 * Zero-asset Web Audio API Tactile Keycap Synthesizer.
 * Muted by default; tuned for warm, ultra-low-fatigue mechanical typing / archival
 * card-riffle acoustics (short 10-45ms low-passed wood/keycap impulses, zero harsh
 * sawtooth waves, zero high-pitched piercing sines).
 */

class RemandSoundEngine {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private noiseBuffer: AudioBuffer | null = null;
  private enabled = false;
  private lastTickAt = 0;

  public isEnabled(): boolean {
    return this.enabled;
  }

  public setEnabled(next: boolean): void {
    this.enabled = next;
    if (next) {
      const ctx = this.ensureContext();
      if (ctx) {
        this.triggerKeyTap(ctx, ctx.currentTime, {
          bodyFreq: 260,
          clickFreq: 1350,
          gain: 0.24,
          duration: 0.026,
        });
      }
    }
  }

  private ensureContext(): AudioContext | null {
    if (typeof window === "undefined") return null;
    if (!this.ctx) {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();

      // Global warm low-pass shelf + restrained master gain so nothing ever pierces
      const warmth = this.ctx.createBiquadFilter();
      warmth.type = "lowpass";
      warmth.frequency.setValueAtTime(2200, this.ctx.currentTime);
      warmth.Q.setValueAtTime(0.7, this.ctx.currentTime);

      const master = this.ctx.createGain();
      master.gain.setValueAtTime(0.32, this.ctx.currentTime);

      master.connect(warmth);
      warmth.connect(this.ctx.destination);
      this.masterGain = master;

      // Pre-build a short reusable noise burst buffer for crisp PBT keycap transients
      const len = Math.floor(this.ctx.sampleRate * 0.045);
      const buf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
      const ch = buf.getChannelData(0);
      for (let i = 0; i < len; i++) {
        ch[i] = (Math.random() * 2 - 1) * Math.exp(-i / (len * 0.22));
      }
      this.noiseBuffer = buf;
    }
    if (this.ctx.state === "suspended") {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  /**
   * Core mechanical keycap ("thock") primitive:
   * 1) Tiny filtered noise transient (finger hitting keycap)
   * 2) Ultra-short pitched woody body resonance (switch bottom-out)
   */
  private triggerKeyTap(
    ctx: AudioContext,
    atTime: number,
    opts: { bodyFreq: number; clickFreq: number; gain: number; duration: number },
  ): void {
    if (!this.masterGain) return;
    const { bodyFreq, clickFreq, gain, duration } = opts;

    // 1. Soft keycap transient
    if (this.noiseBuffer) {
      const noise = ctx.createBufferSource();
      noise.buffer = this.noiseBuffer;

      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.setValueAtTime(clickFreq, atTime);
      bp.Q.setValueAtTime(1.1, atTime);

      const nGain = ctx.createGain();
      nGain.gain.setValueAtTime(gain * 0.55, atTime);
      nGain.gain.exponentialRampToValueAtTime(0.0001, atTime + Math.min(0.022, duration));

      noise.connect(bp);
      bp.connect(nGain);
      nGain.connect(this.masterGain);
      noise.start(atTime);
      noise.stop(atTime + 0.03);
    }

    // 2. Warm woody bottom-out resonance
    const body = ctx.createOscillator();
    const bGain = ctx.createGain();
    body.type = "triangle";
    body.frequency.setValueAtTime(bodyFreq, atTime);
    body.frequency.exponentialRampToValueAtTime(Math.max(55, bodyFreq * 0.56), atTime + duration);

    bGain.gain.setValueAtTime(0.0001, atTime);
    bGain.gain.linearRampToValueAtTime(gain, atTime + 0.0025);
    bGain.gain.exponentialRampToValueAtTime(0.0001, atTime + duration);

    body.connect(bGain);
    bGain.connect(this.masterGain);
    body.start(atTime);
    body.stop(atTime + duration + 0.008);
  }

  /** Satisfying weighted spacebar / Return key thock when locking SHIP or HOLD */
  public playRuleStamp(): void {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    this.triggerKeyTap(ctx, now, {
      bodyFreq: 165,
      clickFreq: 1050,
      gain: 0.42,
      duration: 0.048,
    });
  }

  /** Gentle mechanical typing riffle as the scanline sweeps across 1.65M tokens */
  public playPixelFracture(): void {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    // 7 whisper-soft tactile taps (like brisk typing / flipping thick archival cards)
    const offsets = [0.02, 0.085, 0.145, 0.21, 0.28, 0.355, 0.44];
    offsets.forEach((dt, idx) => {
      const jitter = (idx % 2 === 0 ? 1 : -1) * 18;
      this.triggerKeyTap(ctx, now + dt, {
        bodyFreq: 210 + idx * 14 + jitter,
        clickFreq: 1150 + idx * 65,
        gain: 0.14 + (idx === offsets.length - 1 ? 0.06 : 0),
        duration: 0.022,
      });
    });
  }

  /** Soft double-tap wooden confirmation when SubQ SSA settles onto anchors */
  public playSsaLock(isShip: boolean): void {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    // Gentle muted marimba-like double tap (ascending for SHIP, grounded for HOLD)
    this.triggerKeyTap(ctx, now, {
      bodyFreq: 280,
      clickFreq: 1300,
      gain: 0.22,
      duration: 0.04,
    });
    this.triggerKeyTap(ctx, now + 0.075, {
      bodyFreq: isShip ? 355 : 220,
      clickFreq: isShip ? 1500 : 980,
      gain: 0.25,
      duration: 0.055,
    });
  }

  /** Soft muted double-bump when toggling BM25 RAG lexical echo trap */
  public playRagEcho(): void {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    this.triggerKeyTap(ctx, now, {
      bodyFreq: 175,
      clickFreq: 820,
      gain: 0.22,
      duration: 0.032,
    });
    this.triggerKeyTap(ctx, now + 0.085, {
      bodyFreq: 145,
      clickFreq: 720,
      gain: 0.15,
      duration: 0.03,
    });
  }

  /** Whisper-quiet PBT keycap micro-tick while scrubbing optical field or waveform */
  public playLoupeTick(intensity = 0.3): void {
    if (!this.enabled) return;
    const perfNow = performance.now();
    if (perfNow - this.lastTickAt < 92) return;
    this.lastTickAt = perfNow;

    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const clamped = Math.max(0, Math.min(1, intensity));

    this.triggerKeyTap(ctx, now, {
      bodyFreq: 215 + clamped * 135,
      clickFreq: 1000 + clamped * 480,
      gain: 0.07 + clamped * 0.07,
      duration: 0.016,
    });
  }

  /** Crisp typewriter carriage tap for each Docker verification step */
  public playReplayPulse(status: "PASS" | "FAIL"): void {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    if (status === "PASS") {
      this.triggerKeyTap(ctx, now, {
        bodyFreq: 310,
        clickFreq: 1400,
        gain: 0.22,
        duration: 0.034,
      });
    } else {
      // Soft damped double-thock on FAIL (zero harsh sawtooth)
      this.triggerKeyTap(ctx, now, {
        bodyFreq: 160,
        clickFreq: 850,
        gain: 0.26,
        duration: 0.04,
      });
      this.triggerKeyTap(ctx, now + 0.07, {
        bodyFreq: 132,
        clickFreq: 720,
        gain: 0.18,
        duration: 0.038,
      });
    }
  }
}

export const soundEngine = new RemandSoundEngine();
