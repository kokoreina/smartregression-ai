import { createContext, useContext } from 'react'
import type { components } from '../../types/generated'
type Status = components['schemas']['RepositorySyncStatus']
type Overview = components['schemas']['RepositoryOverview']
type Job = components['schemas']['RepositoryJob'] | components['schemas']['SystemJob']
type Architecture = components['schemas']['SystemArchitectureView']
export type SyncValue = { status: Status | null; architecture: Architecture | null; overview: Overview | null; error: string; supported: boolean; busy: boolean; reading: boolean; check: () => Promise<void>; refresh: () => Promise<void>; readLatest: (architecture?: boolean) => Promise<Job | null> }
export const RepositorySyncContext = createContext<SyncValue | null>(null)
export const useRepositorySync = () => useContext(RepositorySyncContext)
