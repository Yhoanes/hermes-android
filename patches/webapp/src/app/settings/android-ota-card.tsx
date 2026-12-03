import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { type AndroidUpdateState, getAndroidPlatform, isSpanishUi } from '@/lib/android-platform'
import { triggerHaptic } from '@/lib/haptics'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  Loader2,
  RefreshCw,
  ShieldLock
} from '@/lib/icons'
import { cn } from '@/lib/utils'

import { Pill } from './primitives'

const REPO_URL = 'https://github.com/Yhoanes/hermes-android/releases'

export function AndroidOtaCard() {
  const { locale } = useI18n()
  const es = isSpanishUi(locale)
  const platform = getAndroidPlatform()

  const [state, setState] = useState<AndroidUpdateState>(() =>
    platform ? platform.getRawUpdateState() : { type: 'idle' }
  )

  useEffect(() => {
    if (!platform) return
    setState(platform.getRawUpdateState())
    return platform.onRawUpdateStateChanged(next => {
      setState(next || { type: 'idle' })
    })
  }, [platform])

  if (!platform) {
    return null
  }

  const installedVersion = state.installedVersion || platform.getAppVersion() || '2026.9.24-r1'
  const targetVersion = state.version || state.update?.version || ''
  const isChecking = state.type === 'checking for updates'
  const isAvailable = state.type === 'available for download'
  const isDownloading = state.type === 'downloading'
  const isReady = state.type === 'ready'
  const progress = typeof state.progress === 'number' && state.progress >= 0 ? Math.min(100, state.progress) : null

  const statusTone = isReady
    ? 'success'
    : state.error
      ? 'destructive'
      : isDownloading || isAvailable
        ? 'primary'
        : 'muted'

  const statusLabel = isReady
    ? es
      ? `Lista v${targetVersion}`
      : `Ready v${targetVersion}`
    : isDownloading
      ? es
        ? `Descargando${progress !== null ? ` ${progress}%` : '...'}`
        : `Downloading${progress !== null ? ` ${progress}%` : '...'}`
      : isAvailable
        ? es
          ? `Disponible v${targetVersion}`
          : `Available v${targetVersion}`
        : isChecking
          ? es
            ? 'Buscando...'
            : 'Checking...'
          : state.error
            ? es
              ? 'Error'
              : 'Error'
            : es
              ? 'Actualizado'
              : 'Up to date'

  return (
    <div className="rounded-xl border border-(--ui-stroke-tertiary) bg-(--ui-bg-secondary)/55 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-(--ui-text-primary)">
              Hermes Agent for Android
            </span>
            <Pill tone="muted">v{installedVersion}</Pill>
            <Pill tone={statusTone}>
              {isReady && <CheckCircle2 className="size-3" />}
              {statusLabel}
            </Pill>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-(--ui-text-tertiary)">
            <span className="inline-flex items-center gap-1">
              <ShieldLock className="size-3.5" />
              {es ? 'Firma RSA-4096 · Verificación SHA-256' : 'RSA-4096 Signed · SHA-256 Verified'}
            </span>
            <span className="font-mono text-[0.7rem]">arm64-v8a</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isReady ? (
            <Button
              onClick={() => {
                triggerHaptic('crisp')
                void platform.applyUpdate()
              }}
              size="sm"
            >
              <Download className="size-3.5" />
              {es ? `Instalar v${targetVersion}` : `Install v${targetVersion}`}
            </Button>
          ) : (
            <Button
              disabled={isChecking || isDownloading}
              onClick={() => {
                triggerHaptic('crisp')
                void platform.checkUpdates(true)
              }}
              size="sm"
              variant="outline"
            >
              {isChecking || isDownloading ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <RefreshCw className="size-3.5" />
              )}
              {isChecking
                ? es
                  ? 'Comprobando...'
                  : 'Checking...'
                : es
                  ? 'Buscar actualizaciones'
                  : 'Check for updates'}
            </Button>
          )}

          <Button
            aria-label={es ? 'Ver lanzamientos en GitHub' : 'View GitHub Releases'}
            onClick={() => platform.openExternal(REPO_URL)}
            size="sm"
            variant="ghost"
          >
            <ExternalLink className="size-3.5" />
          </Button>
        </div>
      </div>

      {/* Live download progress bar */}
      {isDownloading && (
        <div className="mt-3">
          <div className="mb-1 flex items-center justify-between text-xs text-(--ui-text-tertiary)">
            <span>
              {es
                ? `Descargando HermesAgent v${targetVersion} y verificando firma...`
                : `Downloading HermesAgent v${targetVersion} & verifying signature...`}
            </span>
            {progress !== null && <span className="font-mono">{progress}%</span>}
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-(--ui-stroke-tertiary)">
            <div
              className={cn(
                'h-full rounded-full bg-(--ui-accent-primary,currentColor) transition-all duration-300',
                progress === null && 'w-1/3 animate-pulse'
              )}
              style={progress !== null ? { width: `${progress}%` } : undefined}
            />
          </div>
        </div>
      )}

      {/* Status result / error note */}
      {state.error ? (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          <AlertCircle className="mt-0.5 size-3.5 shrink-0" />
          <span>{state.error}</span>
        </div>
      ) : state.result ? (
        <p className="mt-2.5 text-xs text-(--ui-text-tertiary)">{state.result}</p>
      ) : (
        <p className="mt-2.5 text-xs text-(--ui-text-tertiary)">
          {es
            ? 'Las actualizaciones OTA se descargan de GitHub Releases (Yhoanes/hermes-android) y se instalan conservando tu configuración y sesiones.'
            : 'OTA updates are pulled from GitHub Releases (Yhoanes/hermes-android) and installed in-place while preserving your config and sessions.'}
        </p>
      )}
    </div>
  )
}
