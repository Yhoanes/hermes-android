import { useCallback, useEffect, useMemo, useState } from 'react'

import { Button } from '@/components/ui/button'
import { SearchField } from '@/components/ui/search-field'
import { Switch } from '@/components/ui/switch'
import { useI18n } from '@/i18n'
import {
  type AndroidInstalledPlugin,
  type AndroidPluginCatalogItem,
  getAndroidPlatform,
  isSpanishUi
} from '@/lib/android-platform'
import { triggerHaptic } from '@/lib/haptics'
import {
  CheckCircle2,
  Cpu,
  Download,
  ExternalLink,
  Loader2,
  Package,
  RefreshCw,
  Trash2
} from '@/lib/icons'
import { queryClient } from '@/lib/query-client'
import { cn } from '@/lib/utils'
import { confirm } from '@/store/confirm'
import { notify, notifyError } from '@/store/notifications'

import { Pill } from '../../settings/primitives'
import { SKILLS_QUERY_KEY } from '../skills/skills-data'
import { TOOLSETS_QUERY_KEY } from '../toolsets/toolsets-data'

interface GatewayLike {
  request: (method: string, params?: Record<string, unknown>) => Promise<unknown>
}

interface AndroidArm64TabProps {
  gateway?: GatewayLike | null
  onInstalledCountChange?: (count: number) => void
  onQueryChange: (q: string) => void
  query: string
}

type FilterMode = 'all' | 'installed'

function compareVersions(a?: string, b?: string): number {
  const pa = (a ?? '0').replace(/^v/i, '').split('.').map(n => Number.parseInt(n, 10) || 0)
  const pb = (b ?? '0').replace(/^v/i, '').split('.').map(n => Number.parseInt(n, 10) || 0)
  const len = Math.max(pa.length, pb.length)
  for (let i = 0; i < len; i++) {
    const diff = (pa[i] ?? 0) - (pb[i] ?? 0)
    if (diff !== 0) return diff
  }
  return 0
}

export function AndroidArm64Tab({
  gateway,
  onInstalledCountChange,
  onQueryChange,
  query
}: AndroidArm64TabProps) {
  const { locale } = useI18n()
  const es = isSpanishUi(locale)
  const platform = getAndroidPlatform()

  const [catalog, setCatalog] = useState<AndroidPluginCatalogItem[]>([])
  const [repo, setRepo] = useState('Yhoanes/antigravity-android-plugins')
  const [source, setSource] = useState<string>('bundled')
  const [installed, setInstalled] = useState<Record<string, AndroidInstalledPlugin>>({})
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [busyMap, setBusyMap] = useState<Record<string, string>>({})
  const [filter, setFilter] = useState<FilterMode>('all')

  const refreshInstalled = useCallback(() => {
    if (!platform) return
    const map = platform.listInstalledPlugins()
    setInstalled(map)
    const count = Object.values(map).filter(v => v?.installed).length
    onInstalledCountChange?.(count)
  }, [onInstalledCountChange, platform])

  const loadCatalog = useCallback(
    async (force: boolean) => {
      if (!platform) return
      if (force) setRefreshing(true)
      else setLoading(true)
      try {
        const res = await platform.getPluginsCatalog(force)
        setCatalog(Array.isArray(res?.plugins) ? res.plugins : [])
        if (res?.repo) setRepo(res.repo)
        if (res?.source) setSource(res.source)
        refreshInstalled()
      } catch (err) {
        notifyError(err, es ? 'No se pudo cargar el catálogo ARM64' : 'Failed to load ARM64 catalog')
      } finally {
        setLoading(false)
        setRefreshing(false)
      }
    },
    [es, platform, refreshInstalled]
  )

  useEffect(() => {
    void loadCatalog(false)
  }, [loadCatalog])

  const syncGatewayMcp = useCallback(async () => {
    await Promise.allSettled([
      queryClient.invalidateQueries({ queryKey: SKILLS_QUERY_KEY }),
      queryClient.invalidateQueries({ queryKey: TOOLSETS_QUERY_KEY }),
      gateway ? gateway.request('reload.mcp', {}) : Promise.resolve()
    ])
  }, [gateway])

  const setPluginBusy = (name: string, action: string | null) => {
    setBusyMap(prev => {
      const next = { ...prev }
      if (action) next[name] = action
      else delete next[name]
      return next
    })
  }

  const handleInstall = async (item: AndroidPluginCatalogItem) => {
    if (!platform) return
    triggerHaptic('crisp')
    setPluginBusy(item.name, 'installing')
    try {
      const res = await platform.installPlugin(item)
      if (!res?.ok) {
        throw new Error(res?.error || (es ? 'Error al instalar plugin' : 'Plugin install failed'))
      }
      refreshInstalled()
      await syncGatewayMcp()
      notify({
        kind: 'success',
        message: es
          ? `${item.displayName || item.name} instalado y sincronizado con Hermes MCP`
          : `${item.displayName || item.name} installed and synced to Hermes MCP`
      })
    } catch (err) {
      notifyError(err, es ? `Error instalando ${item.name}` : `Failed to install ${item.name}`)
    } finally {
      setPluginBusy(item.name, null)
    }
  }

  const handleToggle = async (item: AndroidPluginCatalogItem, enable: boolean) => {
    if (!platform) return
    triggerHaptic('selection')
    setPluginBusy(item.name, 'toggling')
    try {
      const res = await platform.togglePlugin(item.name, enable)
      if (!res?.ok) {
        throw new Error(res?.error || (es ? 'Error al cambiar estado' : 'Toggle failed'))
      }
      refreshInstalled()
      await syncGatewayMcp()
      notify({
        kind: 'success',
        message: enable
          ? es
            ? `${item.displayName || item.name} activado`
            : `${item.displayName || item.name} enabled`
          : es
            ? `${item.displayName || item.name} desactivado`
            : `${item.displayName || item.name} disabled`
      })
    } catch (err) {
      notifyError(err, es ? `No se pudo actualizar ${item.name}` : `Failed to update ${item.name}`)
    } finally {
      setPluginBusy(item.name, null)
    }
  }

  const handleUninstall = (item: AndroidPluginCatalogItem) => {
    if (!platform) return
    const label = item.displayName || item.name
    void confirm({
      confirmLabel: es ? 'Desinstalar' : 'Uninstall',
      description: es
        ? `Se eliminará ${label}, sus binarios ARM64 locales y sus servidores MCP de config.yaml.`
        : `Removes ${label}, its local ARM64 binaries, and its MCP server entries from config.yaml.`,
      destructive: true,
      title: es ? `¿Desinstalar ${label}?` : `Uninstall ${label}?`
    }).then(async ok => {
      if (!ok) return
      setPluginBusy(item.name, 'uninstalling')
      try {
        const res = await platform.uninstallPlugin(item.name)
        if (!res?.ok) {
          throw new Error(res?.error || (es ? 'Error al desinstalar' : 'Uninstall failed'))
        }
        refreshInstalled()
        await syncGatewayMcp()
        notify({
          kind: 'success',
          message: es ? `${label} desinstalado` : `${label} uninstalled`
        })
      } catch (err) {
        notifyError(err, es ? `Error desinstalando ${label}` : `Failed to uninstall ${label}`)
      } finally {
        setPluginBusy(item.name, null)
      }
    })
  }

  const installedCount = useMemo(
    () => Object.values(installed).filter(v => v?.installed).length,
    [installed]
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return catalog.filter(item => {
      const state = installed[item.name]
      if (filter === 'installed' && !state?.installed) return false
      if (!q) return true
      const hay = `${item.name} ${item.displayName ?? ''} ${item.description ?? ''} ${item.descriptionEs ?? ''}`.toLowerCase()
      return hay.includes(q)
    })
  }, [catalog, filter, installed, query])

  if (!platform) {
    return null
  }

  return (
    <div className="flex h-full min-h-0 flex-col overflow-y-auto px-5 pb-20 pt-3">
      {/* Header bar */}
      <div className="mb-4 flex flex-wrap items-center gap-2.5">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Cpu className="size-4 shrink-0 text-(--ui-text-secondary)" />
            <h2 className="text-sm font-semibold text-(--ui-text-primary)">
              {es ? 'Catálogo de Plugins Nativos ARM64' : 'Native ARM64 Plugins Catalog'}
            </h2>
            <Pill tone="primary">arm64-v8a</Pill>
            <Pill tone="muted">{catalog.length}</Pill>
          </div>
          <p className="mt-1 text-xs text-(--ui-text-tertiary)">
            {es
              ? 'Instala servidores MCP compilados en Rust/ARM64 en 1 toque sin Docker ni Termux. Se sincronizan automáticamente con Hermes.'
              : '1-tap Rust/ARM64 MCP servers compiled natively for Android without Docker or Termux. Auto-synced with Hermes.'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            disabled={refreshing}
            onClick={() => void loadCatalog(true)}
            size="sm"
            variant="outline"
          >
            <RefreshCw className={cn('size-3.5', refreshing && 'animate-spin')} />
            {es ? 'Actualizar' : 'Refresh'}
          </Button>
          <Button
            onClick={() => platform.openExternal(`https://github.com/${repo}`)}
            size="sm"
            variant="ghost"
          >
            <ExternalLink className="size-3.5" />
          </Button>
        </div>
      </div>

      {/* Search & filter row */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <SearchField
          containerClassName="min-w-[200px] flex-1"
          inputClassName="flex-1"
          onChange={onQueryChange}
          placeholder={es ? 'Buscar plugins ARM64 (Blender, Ghidra, GitHub, ADB...)' : 'Search ARM64 plugins (Blender, Ghidra, GitHub, ADB...)'}
          value={query}
        />
        <div className="inline-flex rounded-lg border border-(--ui-stroke-tertiary) bg-(--ui-bg-secondary)/50 p-0.5 text-xs">
          <button
            className={cn(
              'rounded-md px-2.5 py-1 font-medium transition',
              filter === 'all'
                ? 'bg-(--ui-bg-elevated) text-(--ui-text-primary) shadow-xs'
                : 'text-(--ui-text-tertiary) hover:text-(--ui-text-secondary)'
            )}
            onClick={() => setFilter('all')}
            type="button"
          >
            {es ? `Todos (${catalog.length})` : `All (${catalog.length})`}
          </button>
          <button
            className={cn(
              'rounded-md px-2.5 py-1 font-medium transition',
              filter === 'installed'
                ? 'bg-(--ui-bg-elevated) text-(--ui-text-primary) shadow-xs'
                : 'text-(--ui-text-tertiary) hover:text-(--ui-text-secondary)'
            )}
            onClick={() => setFilter('installed')}
            type="button"
          >
            {es ? `Instalados (${installedCount})` : `Installed (${installedCount})`}
          </button>
        </div>
      </div>

      {/* Plugin cards */}
      {loading ? (
        <div className="flex flex-1 items-center justify-center py-16 text-xs text-(--ui-text-tertiary)">
          <Loader2 className="mr-2 size-4 animate-spin" />
          {es ? 'Sincronizando catálogo ARM64...' : 'Syncing ARM64 catalog...'}
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-(--ui-stroke-tertiary) px-6 py-12 text-center">
          <Package className="mb-2 size-6 text-(--ui-text-quaternary)" />
          <p className="text-sm font-medium text-(--ui-text-secondary)">
            {filter === 'installed'
              ? es
                ? 'Aún no tienes plugins ARM64 instalados'
                : 'No ARM64 plugins installed yet'
              : es
                ? 'Ningún plugin coincide con tu búsqueda'
                : 'No plugins match your search'}
          </p>
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {filtered.map(item => {
            const state = installed[item.name]
            const isInst = Boolean(state?.installed)
            const isOn = Boolean(state?.enabled)
            const busy = busyMap[item.name]
            const hasUpdate = isInst && compareVersions(item.version, state?.version) > 0
            const desc = (es ? item.descriptionEs || item.description : item.description || item.descriptionEs) || ''

            return (
              <div
                className={cn(
                  'flex flex-col justify-between gap-3 rounded-xl border p-4 transition',
                  isInst
                    ? 'border-(--ui-stroke-secondary) bg-(--ui-bg-secondary)/70'
                    : 'border-(--ui-stroke-tertiary) bg-(--ui-bg-secondary)/35 hover:border-(--ui-stroke-secondary)'
                )}
                key={item.name}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="truncate text-sm font-semibold text-(--ui-text-primary)">
                          {item.displayName || item.name}
                        </span>
                        {item.version && (
                          <span className="font-mono text-[0.68rem] text-(--ui-text-tertiary)">
                            v{item.version}
                          </span>
                        )}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-1.5">
                        <Pill tone="muted">{item.name}</Pill>
                        {isInst && (
                          <Pill tone={isOn ? 'success' : 'warn'}>
                            {isOn && <CheckCircle2 className="size-3" />}
                            {isOn
                              ? es
                                ? 'Activo'
                                : 'Active'
                              : es
                                ? 'Pausado'
                                : 'Paused'}
                          </Pill>
                        )}
                      </div>
                    </div>

                    {isInst && (
                      <Switch
                        aria-label={item.displayName || item.name}
                        checked={isOn}
                        disabled={Boolean(busy)}
                        onCheckedChange={next => void handleToggle(item, next)}
                      />
                    )}
                  </div>

                  <p className="mt-2.5 text-xs leading-relaxed text-(--ui-text-secondary)">
                    {desc}
                  </p>
                </div>

                <div className="flex items-center justify-between gap-2 border-t border-(--ui-stroke-tertiary)/70 pt-3">
                  <span className="text-[0.68rem] text-(--ui-text-quaternary)">
                    {source === 'live' || source === 'cache' ? repo : `${repo} (offline)`}
                  </span>

                  <div className="flex items-center gap-1.5">
                    {!isInst ? (
                      <Button
                        disabled={Boolean(busy)}
                        onClick={() => void handleInstall(item)}
                        size="sm"
                      >
                        {busy === 'installing' ? (
                          <Loader2 className="size-3.5 animate-spin" />
                        ) : (
                          <Download className="size-3.5" />
                        )}
                        {busy === 'installing'
                          ? es
                            ? 'Instalando...'
                            : 'Installing...'
                          : es
                            ? 'Instalar'
                            : 'Install'}
                      </Button>
                    ) : (
                      <>
                        {hasUpdate && (
                          <Button
                            disabled={Boolean(busy)}
                            onClick={() => void handleInstall(item)}
                            size="sm"
                            variant="outline"
                          >
                            {busy === 'installing' ? (
                              <Loader2 className="size-3.5 animate-spin" />
                            ) : (
                              <RefreshCw className="size-3.5" />
                            )}
                            {es ? `Actualizar a v${item.version}` : `Update to v${item.version}`}
                          </Button>
                        )}
                        <Button
                          aria-label={es ? `Desinstalar ${item.name}` : `Uninstall ${item.name}`}
                          className="text-destructive hover:text-destructive"
                          disabled={Boolean(busy)}
                          onClick={() => handleUninstall(item)}
                          size="sm"
                          variant="ghost"
                        >
                          {busy === 'uninstalling' ? (
                            <Loader2 className="size-3.5 animate-spin" />
                          ) : (
                            <Trash2 className="size-3.5" />
                          )}
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
