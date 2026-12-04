import { useMemo, useState } from 'react'
import { Inbox, Pencil, Plus, Search, SearchX, Trash2 } from 'lucide-react'
import { Card } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import Modal from '@/components/shared/Modal'
import EmptyState from '@/components/shared/EmptyState'
import { cn } from '@/lib/utils'
import type { FormErrors, FormValues } from '@/lib/validation'

export interface FieldSpec {
  key: string
  label: string
  type: 'text' | 'number' | 'select' | 'time' | 'slots' | 'multi-select'
  options?: { value: string; label: string }[]
  placeholder?: string
  hint?: string
  lockOnEdit?: boolean
}
export interface Column<T> { header: string; render: (item: T) => React.ReactNode }
export interface FilterSpec<T> { label: string; options: { value: string; label: string }[]; match: (item: T, value: string) => boolean }

interface Props<T extends { id: string }> {
  noun: string
  items: T[]
  columns: Column<T>[]
  fields: FieldSpec[]
  slotOptions: { value: string; label: string }[]
  newValues: () => FormValues
  toValues: (item: T) => FormValues
  build: (v: FormValues) => T
  validate: (v: FormValues, editing: boolean) => FormErrors
  onSave: (item: T, isEdit: boolean) => void
  onDelete: (item: T) => void
  searchText: (item: T) => string
  filter?: FilterSpec<T>
}

const inputCls = (err?: string) => cn('w-full rounded-lg border bg-white px-3 py-2 text-sm outline-none transition focus:ring-2', err ? 'border-danger focus:ring-danger/20' : 'border-line focus:border-primary focus:ring-primary/20')

export default function EntityManager<T extends { id: string }>(p: Props<T>) {
  const [query, setQuery] = useState('')
  const [filterValue, setFilterValue] = useState('all')
  const [editing, setEditing] = useState<T | null>(null)
  const [adding, setAdding] = useState(false)
  const [deleting, setDeleting] = useState<T | null>(null)
  const [values, setValues] = useState<FormValues>({})
  const [errors, setErrors] = useState<FormErrors>({})

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    return p.items.filter((i) => (!q || p.searchText(i).toLowerCase().includes(q)) && (!p.filter || filterValue === 'all' || p.filter.match(i, filterValue)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.items, query, filterValue])

  const openAdd = () => { setValues(p.newValues()); setErrors({}); setEditing(null); setAdding(true) }
  const openEdit = (i: T) => { setValues(p.toValues(i)); setErrors({}); setEditing(i); setAdding(true) }
  const close = () => setAdding(false)
  const set = (k: string, v: string | string[]) => { setValues((s) => ({ ...s, [k]: v })); if (errors[k]) setErrors((e) => ({ ...e, [k]: '' })) }
  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const errs = p.validate(values, !!editing)
    setErrors(errs)
    if (Object.values(errs).some(Boolean)) return
    p.onSave(p.build(values), !!editing)
    close()
  }
  const filtering = query || filterValue !== 'all'

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2 border-b border-line p-4">
        <div className="relative min-w-[200px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={`Search ${p.noun.toLowerCase()}s…`} aria-label={`Search ${p.noun}s`} className={cn(inputCls(), 'pl-9')} />
        </div>
        {p.filter && (
          <select aria-label={p.filter.label} value={filterValue} onChange={(e) => setFilterValue(e.target.value)} className={cn(inputCls(), 'w-auto')}>
            <option value="all">{p.filter.label}: all</option>
            {p.filter.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        )}
        <Button variant="primary" onClick={openAdd}><Plus className="size-4" />Add {p.noun}</Button>
      </div>

      {p.items.length === 0 ? (
        <EmptyState icon={Inbox} title={`No ${p.noun.toLowerCase()}s yet`} text={`Add a ${p.noun.toLowerCase()} or reload the configuration from the backend.`} />
      ) : visible.length === 0 ? (
        <EmptyState icon={SearchX} title="No matches" text="Try a different search term or clear the filter." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-surface text-xs text-muted">
              <tr>
                {p.columns.map((c) => <th key={c.header} className="px-4 py-2.5 font-medium">{c.header}</th>)}
                <th className="w-24 px-4 py-2.5 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((i) => (
                <tr key={i.id} className="border-t border-line transition-colors hover:bg-surface/70">
                  {p.columns.map((c) => <td key={c.header} className="px-4 py-3 align-middle">{c.render(i)}</td>)}
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      <button aria-label={`Edit ${i.id}`} onClick={() => openEdit(i)} className="rounded-md p-1.5 text-muted hover:bg-primary-soft hover:text-primary"><Pencil className="size-4" /></button>
                      <button aria-label={`Delete ${i.id}`} onClick={() => setDeleting(i)} className="rounded-md p-1.5 text-muted hover:bg-[#FDECEC] hover:text-danger"><Trash2 className="size-4" /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="border-t border-line px-4 py-2.5 text-xs text-muted">
        Showing {visible.length} of {p.items.length} {p.noun.toLowerCase()}{p.items.length === 1 ? '' : 's'}
        {filtering && (
          <button className="ml-2 text-primary hover:underline" onClick={() => { setQuery(''); setFilterValue('all') }}>Clear filters</button>
        )}
      </div>

      {adding && (
        <Modal title={editing ? `Edit ${p.noun} ${editing.id}` : `Add ${p.noun}`} onClose={close}
          footer={<><Button onClick={close}>Cancel</Button><Button variant="primary" type="submit" form="entity-form">{editing ? 'Save changes' : `Add ${p.noun}`}</Button></>}>
          <form id="entity-form" onSubmit={submit} noValidate className="space-y-4">
            {p.fields.map((f) => (
              <div key={f.key}>
                <label className="mb-1 block text-xs font-medium" htmlFor={`f-${f.key}`}>{f.label}</label>
                {f.type === 'select' ? (
                  <select id={`f-${f.key}`} value={values[f.key] as string} onChange={(e) => set(f.key, e.target.value)} className={inputCls(errors[f.key])}>
                    {f.key === 'lecturerId' && <option value="">Select…</option>}
                    {f.options!.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                ) : f.type === 'slots' ? (
                  <div id={`f-${f.key}`}>
                    {p.slotOptions.length === 0 ? <p className="text-xs text-muted">Define time slots first.</p> : (
                      <>
                        <div className="flex flex-wrap gap-2">
                          {p.slotOptions.map((o) => {
                            const on = (values[f.key] as string[]).includes(o.value)
                            return (
                              <button type="button" key={o.value} aria-pressed={on}
                                onClick={() => set(f.key, on ? (values[f.key] as string[]).filter((x) => x !== o.value) : [...(values[f.key] as string[]), o.value])}
                                className={cn('rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors', on ? 'border-primary bg-primary-soft text-primary' : 'border-line text-muted hover:bg-surface')}>
                                {o.label}
                              </button>
                            )
                          })}
                        </div>
                        <div className="mt-2 flex gap-3 text-xs">
                          <button type="button" className="text-primary hover:underline" onClick={() => set(f.key, p.slotOptions.map((o) => o.value))}>Select all</button>
                          <button type="button" className="text-muted hover:underline" onClick={() => set(f.key, [])}>Clear</button>
                        </div>
                      </>
                    )}
                  </div>
                ) : f.type === 'multi-select' ? (
                  <div id={`f-${f.key}`}>
                    {f.options?.length ? (
                      <>
                        <div className="flex flex-wrap gap-2">
                          {f.options.map((o) => {
                            const selected = Array.isArray(values[f.key]) && values[f.key].includes(o.value)
                            const selectedValues = Array.isArray(values[f.key]) ? values[f.key] as string[] : []
                            return (
                              <button type="button" key={o.value} aria-pressed={selected}
                                onClick={() => set(f.key, selected ? selectedValues.filter((x) => x !== o.value) : [...selectedValues, o.value])}
                                className={cn('rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors', selected ? 'border-primary bg-primary-soft text-primary' : 'border-line text-muted hover:bg-surface')}>
                                {o.label}
                              </button>
                            )
                          })}
                        </div>
                        <p className="mt-2 text-xs text-muted">
                          {(values[f.key] as string[] | undefined)?.length ?? 0} selected
                        </p>
                      </>
                    ) : <p className="text-xs text-muted">Add courses before defining student groups.</p>}
                  </div>
                ) : (
                  <input id={`f-${f.key}`} type={f.type === 'number' ? 'number' : f.type === 'time' ? 'time' : 'text'} value={values[f.key] as string}
                    disabled={f.lockOnEdit && !!editing} placeholder={f.placeholder} onChange={(e) => set(f.key, e.target.value)}
                    className={cn(inputCls(errors[f.key]), f.lockOnEdit && editing && 'bg-surface text-muted')} />
                )}
                {errors[f.key] ? <p className="mt-1 text-xs text-danger">{errors[f.key]}</p> : f.hint ? <p className="mt-1 text-xs text-muted">{f.hint}</p> : null}
              </div>
            ))}
          </form>
        </Modal>
      )}
      {deleting && (
        <Modal title={`Delete ${p.noun}`} onClose={() => setDeleting(null)}
          footer={<><Button onClick={() => setDeleting(null)}>Cancel</Button><Button variant="danger" onClick={() => { p.onDelete(deleting); setDeleting(null) }}>Delete</Button></>}>
          <p className="text-sm">Delete <span className="font-semibold">{deleting.id}</span>? This changes the shared configuration used by every page.</p>
        </Modal>
      )}
    </Card>
  )
}
