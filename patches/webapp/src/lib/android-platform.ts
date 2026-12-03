export interface AndroidPluginCatalogItem {
  name: string
  displayName?: string
  version?: string
  description?: string
  descriptionEs?: string
  archiveUrl: string
  sha256?: string
  id?: string
}

export interface AndroidPluginCatalogResponse {
  plugins: AndroidPluginCatalogItem[]
  source?: string
  repo?: string
}

export interface AndroidInstalledPlugin {
  installed: boolean
  enabled: boolean
  version?: string
}

export interface AndroidPluginOpResult {
  ok: boolean
  error?: string
  plugin?: string
  enabled?: boolean
}

export interface AndroidUpdateState {
  type: 'idle' | 'checking for updates' | 'available for download' | 'downloading' | 'ready' | string
  installedVersion?: string
  version?: string
  progress?: number
  result?: string
  error?: string
  update?: { version?: string }
}

export interface NativeSpeechOptions {
  language?: string
  onReady?: () => void
  onLevel?: (level: number) => void
  onPartial?: (text: string) => void
  onFinal?: (text: string) => void
  onError?: (error: Error) => void
}

export interface NativeSpeechController {
  stop(): void
  cancel(): void
}

export interface AndroidPlatformFacade {
  getAppVersion(): string
  pickDirectory(): Promise<string | null>
  openExternal(url: string): void
  onUiReady(): void
  postNotification(title: string, body: string): void
  isNativeSttAvailable?(): boolean
  startNativeSpeech?(options: NativeSpeechOptions): NativeSpeechController
  requestMicrophoneAccess?(): Promise<boolean>
  isOledEnabled(): boolean
  setOledEnabled(enabled: boolean): void
  onOledChanged(cb: (enabled: boolean) => void): () => void
  getRawUpdateState(): AndroidUpdateState
  onRawUpdateStateChanged(cb: (state: AndroidUpdateState) => void): () => void
  checkUpdates(manual?: boolean): Promise<void>
  applyUpdate(): Promise<void>
  getPluginsCatalog(forceRefresh?: boolean): Promise<AndroidPluginCatalogResponse>
  listInstalledPlugins(): Record<string, AndroidInstalledPlugin>
  installPlugin(item: AndroidPluginCatalogItem): Promise<AndroidPluginOpResult>
  togglePlugin(name: string, enabled: boolean): Promise<AndroidPluginOpResult>
  uninstallPlugin(name: string): Promise<AndroidPluginOpResult>
}

declare global {
  interface Window {
    __HM_ANDROID_PLATFORM__?: AndroidPlatformFacade
  }
}

export function getAndroidPlatform(): AndroidPlatformFacade | null {
  if (typeof window === 'undefined') {
    return null
  }
  return window.__HM_ANDROID_PLATFORM__ ?? null
}

export function isSpanishUi(locale?: string): boolean {
  const raw = locale || (typeof navigator !== 'undefined' ? navigator.language : '') || ''
  return raw.toLowerCase().startsWith('es')
}
