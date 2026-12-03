import { hermesApiAs, type ResolvedOwner } from '@/api/client'
import { getAndroidPlatform, type NativeSpeechController, type NativeSpeechOptions } from '@/lib/android-platform'

interface AndroidVoiceStatusResponse {
  ok?: boolean
  stt_provider?: string
  has_backend_stt?: boolean
  language?: string | null
}

export interface AndroidNativeSttResolution {
  enabled: boolean
  language?: string
}

const STATUS_TTL_MS = 10_000
let cachedStatus: { at: number; hasBackendStt: boolean; language?: string } | null = null

/**
 * Use Android's native SpeechRecognizer when running inside Hermes Agent for Android
 * and no backend STT provider (faster-whisper, whisper.cpp, Groq, OpenAI, Mistral, etc.)
 * is currently configured. If the user configures a backend STT provider later, we honor it.
 */
export async function resolveAndroidNativeStt(owner: ResolvedOwner): Promise<AndroidNativeSttResolution> {
  const platform = getAndroidPlatform()

  if (!platform?.isNativeSttAvailable?.() || !platform.startNativeSpeech) {
    return { enabled: false }
  }

  if (cachedStatus && Date.now() - cachedStatus.at < STATUS_TTL_MS) {
    return {
      enabled: !cachedStatus.hasBackendStt,
      language: cachedStatus.language
    }
  }

  try {
    const res = await hermesApiAs<AndroidVoiceStatusResponse>(owner, {
      path: '/api/android/voice-status'
    })
    const hasBackendStt = Boolean(res?.has_backend_stt)
    const language = typeof res?.language === 'string' && res.language.trim() ? res.language.trim() : undefined

    cachedStatus = { at: Date.now(), hasBackendStt, language }

    return {
      enabled: !hasBackendStt,
      language
    }
  } catch {
    // If probe fails on Android, fall back to native STT when available so voice still works.
    return { enabled: true }
  }
}

export function openAndroidNativeStt(options: NativeSpeechOptions): NativeSpeechController | null {
  const platform = getAndroidPlatform()

  if (!platform?.startNativeSpeech) {
    return null
  }

  return platform.startNativeSpeech(options)
}
