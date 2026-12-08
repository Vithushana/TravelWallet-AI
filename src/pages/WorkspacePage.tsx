import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import {
  ArrowLeftRight,
  Bot,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  FileBarChart,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  PiggyBank,
  Plane,
  Plus,
  ReceiptText,
  Search,
  Settings,
  Sun,
  WalletCards,
  Bell,
  Trash2,
  Pencil,
  Check,
} from 'lucide-react'
import { Link, NavLink, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ApiError, apiClient } from '../lib/api'
import type { User } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import './WorkspacePage.css'

type PageId =
  | 'transactions' | 'budgets' | 'savings-goals' | 'trips' | 'trip-create'
  | 'trip-detail' | 'travel-planner' | 'receipts' | 'ai-assistant' | 'reports'
  | 'notifications' | 'profile' | 'settings' | 'help'

const CURRENT_DATE = new Date().toISOString().slice(0, 10)
const CURRENT_MONTH = CURRENT_DATE.slice(0, 7)
const CURRENT_YEAR = Number(CURRENT_DATE.slice(0, 4))

interface Transaction {
  id: string
  kind: 'income' | 'expense'
  amount: string
  currency: string
  description: string
  category: string
  occurred_at: string
  payment_method: string
}

interface Category {
  id: string
  name: string
  kind: 'income' | 'expense'
}

interface Budget {
  id: string
  name: string
  month: string
  limit_amount: string
  used_amount: string
  remaining_amount: string
  utilization_percent: string
  category?: string | null
  currency: string
}

interface Goal {
  id: string
  name: string
  target_amount: string
  saved_amount: string
  progress_percent: string
  currency: string
  status: string
}

interface Trip {
  id: string
  name: string
  destination: string
  departure_location: string
  start_date: string
  end_date: string
  travelers: number
  planned_budget: string
  spent_base_amount: string
  remaining_base_amount: string
  currency: string
  base_currency: string
  status: string
}

interface Notice {
  id: string
  title: string
  message: string
  read_at: string | null
  created_at: string
}

const navigation = [
  { label: 'Overview', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Transactions', to: '/transactions', icon: ArrowLeftRight },
  { label: 'Budgets', to: '/budgets', icon: WalletCards },
  { label: 'Savings Goals', to: '/savings-goals', icon: PiggyBank },
  { label: 'My Trips', to: '/trips', icon: Plane },
  { label: 'AI Travel Planner', to: '/travel-planner', icon: MapPin },
  { label: 'Receipts', to: '/receipts', icon: ReceiptText },
  { label: 'AI Assistant', to: '/ai-assistant', icon: Bot },
  { label: 'Reports', to: '/reports', icon: FileBarChart },
]

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
}

function currency(amount: string | number, code: string): string {
  return new Intl.NumberFormat(undefined, { style: 'currency', currency: code }).format(Number(amount))
}

function PageTitle({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="workspace-title"><div><p className="eyebrow">TRAVELWALLET AI</p><h1>{title}</h1><p className="subtitle">{description}</p></div>{action}</div>
}

function Alert({ children, success = false }: { children: ReactNode; success?: boolean }) {
  return <div className={success ? 'workspace-alert success' : 'workspace-alert'} role={success ? 'status' : 'alert'}>{children}</div>
}

function Panel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`workspace-panel ${className}`}>{children}</section>
}

function LoadingOrError({ loading, error, empty = false }: { loading: boolean; error: string; empty?: boolean }) {
  if (loading) return <p className="workspace-muted" role="status">Loading your account data…</p>
  if (error) return <Alert>{error}</Alert>
  if (empty) return <p className="workspace-muted">No records yet. Add one to get started.</p>
  return null
}

export function WorkspacePage({ page }: { page: PageId }) {
  const { tripId } = useParams()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('travelwallet-theme') === 'dark')
  const [searchText, setSearchText] = useState('')
  const { user, signOut } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    function syncTheme(event: Event) {
      const { theme } = (event as CustomEvent<{ theme: string }>).detail
      setDarkMode(theme === 'dark')
    }
    window.addEventListener('travelwallet-theme-change', syncTheme)
    return () => window.removeEventListener('travelwallet-theme-change', syncTheme)
  }, [])

  useEffect(() => {
    document.documentElement.dataset.theme = darkMode ? 'dark' : 'light'
    localStorage.setItem('travelwallet-theme', darkMode ? 'dark' : 'light')
    apiClient.request('/users/me/settings', {
      method: 'PATCH',
      body: { theme: darkMode ? 'dark' : 'light' },
    }).catch(() => undefined)
  }, [darkMode])

  async function logout() {
    await signOut().catch(() => undefined)
    navigate('/login', { replace: true })
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    navigate(`/transactions?search=${encodeURIComponent(searchText.trim())}`)
  }

  return (
    <div className={darkMode ? 'app dark' : 'app'}>
      <aside className={sidebarCollapsed ? 'sidebar collapsed' : 'sidebar'}>
        <div className="brand"><div className="brand-mark"><Plane size={21} /></div><div className="brand-copy"><strong>TravelWallet</strong><span>AI</span></div></div>
        <button className="collapse-button" aria-label="Collapse sidebar" onClick={() => setSidebarCollapsed(!sidebarCollapsed)}>{sidebarCollapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}</button>
        <nav className="nav-list" aria-label="Main navigation">
          {navigation.map(({ label, to, icon: Icon }) => <NavLink key={to} to={to} title={label} onClick={() => setMobileNavOpen(false)} className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}><Icon size={19} /><span>{label}</span></NavLink>)}
        </nav>
        <div className="sidebar-bottom">
          <NavLink to="/settings" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}><Settings size={19} /><span>Settings</span></NavLink>
          <NavLink to="/help" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}><HelpCircle size={19} /><span>Help & Support</span></NavLink>
          <NavLink to="/profile" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}><span className="profile-link-text">Profile</span></NavLink>
          <div className="sidebar-profile"><div className="avatar">{user ? user.name.split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase()).join('') : ''}</div><div className="profile-copy"><strong>{user?.name}</strong><span>{user?.email}</span></div><button aria-label="Sign out" onClick={logout}><LogOut size={17} /></button></div>
        </div>
      </aside>
      {mobileNavOpen && <button className="mobile-overlay" aria-label="Close menu" onClick={() => setMobileNavOpen(false)} />}
      <main className="main">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMobileNavOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
          <form className="search-box" onSubmit={search}><Search size={18} /><input aria-label="Search transactions" placeholder="Search anything..." value={searchText} onChange={(event) => setSearchText(event.target.value)} /><kbd>⌘ K</kbd></form>
          <div className="top-actions">
            <button className="theme-button" onClick={() => setDarkMode(!darkMode)} aria-label="Toggle theme"><Sun size={18} /></button>
            <button className="icon-button" aria-label="Notifications" onClick={() => navigate('/notifications')}><Bell size={19} /></button>
            <button className="currency-button" title="Account base currency" onClick={() => navigate('/settings')}>{user?.base_currency ?? 'SGD'}<ChevronDown size={15} /></button>
          </div>
        </header>
        <div className="content">
          <PageContent page={page} tripId={tripId} user={user} />
        </div>
      </main>
    </div>
  )
}

function PageContent({ page, tripId, user }: { page: PageId; tripId?: string; user: User | null }) {
  switch (page) {
    case 'transactions': return <TransactionsPage user={user} />
    case 'budgets': return <BudgetsPage user={user} />
    case 'savings-goals': return <SavingsGoalsPage user={user} />
    case 'trips': return <TripsPage user={user} />
    case 'trip-create': return <TripFormPage user={user} />
    case 'trip-detail': return <TripDetailPage user={user} tripId={tripId ?? ''} />
    case 'travel-planner': return <TravelPlannerPage user={user} />
    case 'receipts': return <ReceiptsPage user={user} />
    case 'ai-assistant': return <AssistantPage />
    case 'reports': return <ReportsPage />
    case 'notifications': return <NotificationsPage />
    case 'profile': return <ProfilePage user={user} />
    case 'settings': return <SettingsPage />
    case 'help': return <HelpPage />
  }
}

function TransactionsPage({ user }: { user: User | null }) {
  const [items, setItems] = useState<Transaction[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState<Transaction | null>(null)
  const [formKind, setFormKind] = useState<Transaction['kind']>('expense')
  const [kind, setKind] = useState('all')
  const [page, setPage] = useState(1)
  const [searchParams] = useSearchParams()
  const [open, setOpen] = useState(() => searchParams.get('new') === '1')
  const [filterSearch, setFilterSearch] = useState(searchParams.get('search') ?? '')
  const [total, setTotal] = useState(0)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const params = new URLSearchParams({ per_page: '20', page: String(page) })
        if (kind !== 'all') params.set('kind', kind)
        if (filterSearch) params.set('search', filterSearch)
        const [transactionResult, categoryResult] = await Promise.all([
          apiClient.request<{ items: Transaction[]; total: number }>(`/transactions?${params}`),
          apiClient.request<Category[]>('/categories'),
        ])
        if (!active) return
        setItems(transactionResult.items)
        setTotal(transactionResult.total)
        setCategories(categoryResult)
        setError('')
      } catch (reason) {
        if (active) setError(messageOf(reason))
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [page, kind, filterSearch, refresh])

  async function saveTransaction(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const data = Object.fromEntries(form.entries())
    const payload = {
      kind: String(data.kind),
      amount: String(data.amount),
      currency: user?.base_currency ?? 'SGD',
      description: String(data.description),
      category: String(data.category),
      occurred_at: new Date(`${String(data.date)}T12:00:00`).toISOString(),
      payment_method: String(data.payment_method),
    }
    try {
      if (editing) await apiClient.request(`/transactions/${editing.id}`, { method: 'PATCH', body: payload })
      else await apiClient.request('/transactions', { method: 'POST', body: payload })
      setNotice(editing ? 'Transaction updated.' : 'Transaction added.')
      setOpen(false)
      setEditing(null)
      setRefresh((value) => value + 1)
    } catch (reason) {
      setError(messageOf(reason))
    }
  }

  async function removeTransaction(transaction: Transaction) {
    if (!window.confirm(`Delete "${transaction.description}"? This cannot be undone.`)) return
    try {
      await apiClient.request(`/transactions/${transaction.id}`, { method: 'DELETE' })
      setNotice('Transaction deleted.')
      setRefresh((value) => value + 1)
    } catch (reason) { setError(messageOf(reason)) }
  }

  async function createCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    try {
      const category = await apiClient.request<Category>('/categories', {
        method: 'POST',
        body: { name: String(form.get('category_name')), kind: String(form.get('category_kind')) },
      })
      setCategories((current) => [...current, category])
      formElement.reset()
      setNotice('Category created.')
    } catch (reason) { setError(messageOf(reason)) }
  }

  const categoryChoices = categories.filter((category) => category.kind === (editing?.kind ?? formKind))
  return (
    <>
      <PageTitle title="Transactions" description="Review, search, and manage your income and expenses." action={<button className="primary-button" onClick={() => { setEditing(null); setFormKind('expense'); setOpen(true) }}><Plus size={17} /> Add transaction</button>} />
      {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
      <Panel>
        <div className="workspace-toolbar">
          <form className="workspace-search" onSubmit={(event) => { event.preventDefault(); setPage(1); setRefresh((value) => value + 1) }}>
            <Search size={16} /><input aria-label="Filter transactions" value={filterSearch} onChange={(event) => setFilterSearch(event.target.value)} placeholder="Search description…" />
          </form>
          <select aria-label="Filter transaction type" value={kind} onChange={(event) => { setKind(event.target.value); setPage(1) }}><option value="all">All transactions</option><option value="income">Income</option><option value="expense">Expenses</option></select>
        </div>
        <LoadingOrError loading={loading} error="" empty={!loading && !items.length} />
        {items.length > 0 && <div className="data-table-wrap"><table className="data-table"><thead><tr><th>Date</th><th>Description</th><th>Category</th><th>Type</th><th>Amount</th><th>Actions</th></tr></thead><tbody>
          {items.map((item) => <tr key={item.id}><td>{new Date(item.occurred_at).toLocaleDateString()}</td><td>{item.description}</td><td>{item.category}</td><td><span className={`type-pill ${item.kind}`}>{item.kind}</span></td><td className={item.kind === 'income' ? 'positive-amount' : ''}>{item.kind === 'income' ? '+' : '−'}{currency(item.amount, item.currency)}</td><td className="row-actions"><button title="Edit transaction" aria-label={`Edit ${item.description}`} onClick={() => { setEditing(item); setFormKind(item.kind); setOpen(true) }}><Pencil size={15} /></button><button title="Delete transaction" aria-label={`Delete ${item.description}`} onClick={() => void removeTransaction(item)}><Trash2 size={15} /></button></td></tr>)}
        </tbody></table></div>}
        <div className="pagination"><span>{total} record{total === 1 ? '' : 's'}</span><div><button disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {page}</span><button disabled={page * 20 >= total} onClick={() => setPage((value) => value + 1)}>Next</button></div></div>
      </Panel>
      <Panel className="category-editor"><h2>Manage custom categories</h2><form className="inline-form" onSubmit={createCategory}><input name="category_name" required minLength={1} maxLength={60} placeholder="New category name" /><select name="category_kind"><option value="expense">Expense</option><option value="income">Income</option></select><button className="secondary-button"><Plus size={15} /> Add category</button></form></Panel>
      {open && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) { setOpen(false); setEditing(null); setFormKind('expense') } }}><section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="transaction-modal-title"><h2 id="transaction-modal-title">{editing ? 'Edit transaction' : 'Add transaction'}</h2><form className="workspace-form" onSubmit={saveTransaction}>
        <label>Type<select name="kind" value={editing?.kind ?? formKind} onChange={(event) => { const nextKind = event.target.value as Transaction['kind']; setFormKind(nextKind); if (editing) setEditing({ ...editing, kind: nextKind }) }}><option value="expense">Expense</option><option value="income">Income</option></select></label>
        <label>Amount<input name="amount" type="number" step="0.01" min="0.01" required defaultValue={editing?.amount} /></label>
        <label>Description<input name="description" maxLength={160} required defaultValue={editing?.description} /></label>
        <label>Category<select name="category" required defaultValue={editing?.category ?? ''}><option value="" disabled>Select a category</option>{categoryChoices.map((category) => <option key={category.id} value={category.name}>{category.name}</option>)}</select></label>
        <label>Date<input name="date" type="date" required defaultValue={editing ? editing.occurred_at.slice(0, 10) : CURRENT_DATE} /></label>
        <label>Payment method<select name="payment_method" defaultValue={editing?.payment_method ?? 'other'}><option value="cash">Cash</option><option value="credit_card">Credit card</option><option value="debit_card">Debit card</option><option value="bank_transfer">Bank transfer</option><option value="digital_wallet">Digital wallet</option><option value="other">Other</option></select></label>
        <div className="form-actions"><button type="button" className="secondary-button" onClick={() => { setOpen(false); setEditing(null); setFormKind('expense') }}>Cancel</button><button className="primary-button">{editing ? 'Save changes' : 'Add transaction'}</button></div>
      </form></section></div>}
    </>
  )
}

function BudgetsPage({ user }: { user: User | null }) {
  const [budgets, setBudgets] = useState<Budget[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [editingBudget, setEditingBudget] = useState<string | null>(null)
  useEffect(() => {
    Promise.all([apiClient.request<Budget[]>('/budgets'), apiClient.request<Category[]>('/categories')])
      .then(([budgetData, categoryData]) => { setBudgets(budgetData); setCategories(categoryData) })
      .catch((reason: unknown) => setError(messageOf(reason)))
      .finally(() => setLoading(false))
  }, [refresh])
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const formElement = event.currentTarget
    const data = new FormData(formElement)
    try {
      await apiClient.request('/budgets', { method: 'POST', body: {
        name: String(data.get('name')),
        month: String(data.get('month')),
        limit_amount: String(data.get('limit_amount')),
        category: String(data.get('category') ?? '') || null,
      } })
      setNotice('Budget created.')
      setRefresh((value) => value + 1)
      formElement.reset()
    } catch (reason) { setError(messageOf(reason)) }
  }
  async function updateBudget(event: FormEvent<HTMLFormElement>, budgetId: string) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    try {
      await apiClient.request(`/budgets/${budgetId}`, { method: 'PATCH', body: {
        name: String(data.get('name')),
        month: String(data.get('month')),
        limit_amount: String(data.get('limit_amount')),
        category: String(data.get('category') ?? '') || null,
      } })
      setEditingBudget(null)
      setNotice('Budget updated.')
      setRefresh((value) => value + 1)
    } catch (reason) { setError(messageOf(reason)) }
  }
  async function remove(id: string) {
    if (!window.confirm('Delete this budget?')) return
    try { await apiClient.request(`/budgets/${id}`, { method: 'DELETE' }); setRefresh((value) => value + 1) }
    catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="Budgets" description="Set monthly spending limits and track actual expenses." />
    {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
    <Panel><h2>Create a monthly budget</h2><form className="workspace-form form-grid" onSubmit={create}>
      <label>Name<input name="name" required maxLength={80} placeholder="Monthly essentials" /></label>
      <label>Month<input name="month" type="month" required defaultValue={CURRENT_MONTH} /></label>
      <label>Limit ({user?.base_currency})<input name="limit_amount" type="number" min="0.01" step="0.01" required /></label>
      <label>Category<select name="category"><option value="">All expenses</option>{categories.filter((category) => category.kind === 'expense').map((category) => <option key={category.id}>{category.name}</option>)}</select></label>
      <button className="primary-button"><Plus size={16} /> Create budget</button>
    </form></Panel>
    <Panel className="records-panel"><h2>Your budgets</h2><LoadingOrError loading={loading} error="" empty={!loading && !budgets.length} />
      <div className="record-grid">{budgets.map((budget) => {
        const utilization = Math.max(0, Math.min(100, Number(budget.utilization_percent)))
        return <article className="record-card" key={budget.id}><div className="record-card-head"><div><strong>{budget.name}</strong><span>{budget.month} · {budget.category ?? 'All categories'}</span></div><div className="button-row"><button className="secondary-button" aria-label={`Edit ${budget.name}`} onClick={() => setEditingBudget(editingBudget === budget.id ? null : budget.id)}>Edit</button><button aria-label={`Delete ${budget.name}`} onClick={() => void remove(budget.id)}><Trash2 size={15} /></button></div></div>{editingBudget === budget.id && <form className="workspace-form" onSubmit={(event) => void updateBudget(event, budget.id)}><label>Name<input name="name" required maxLength={80} defaultValue={budget.name} /></label><label>Month<input name="month" type="month" required defaultValue={budget.month} /></label><label>Limit ({budget.currency})<input name="limit_amount" type="number" min="0.01" step="0.01" required defaultValue={budget.limit_amount} /></label><label>Category<select name="category" defaultValue={budget.category ?? ''}><option value="">All expenses</option>{categories.filter((category) => category.kind === 'expense').map((category) => <option key={category.id} value={category.name}>{category.name}</option>)}</select></label><div className="button-row"><button type="button" className="secondary-button" onClick={() => setEditingBudget(null)}>Cancel</button><button className="primary-button">Save budget</button></div></form>}<div className="record-numbers"><span>Spent <b>{currency(budget.used_amount, budget.currency)}</b></span><span>Limit <b>{currency(budget.limit_amount, budget.currency)}</b></span></div><div className="progress-bar"><span className={utilization >= 90 ? 'critical' : utilization >= 75 ? 'warning' : ''} style={{ width: `${utilization}%` }} /></div><div className="record-foot">{utilization.toFixed(1)}% used · {currency(budget.remaining_amount, budget.currency)} remaining</div></article>
      })}</div>
    </Panel>
  </>
}

function SavingsGoalsPage({ user }: { user: User | null }) {
  const [goals, setGoals] = useState<Goal[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [contribution, setContribution] = useState<Record<string, string>>({})
  useEffect(() => {
    apiClient.request<Goal[]>('/savings-goals').then(setGoals).catch((reason: unknown) => setError(messageOf(reason))).finally(() => setLoading(false))
  }, [refresh])
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const formElement = event.currentTarget
    const data = new FormData(formElement)
    try {
      await apiClient.request('/savings-goals', { method: 'POST', body: {
        name: String(data.get('name')),
        target_amount: String(data.get('target_amount')),
        currency: user?.base_currency ?? 'SGD',
        target_date: String(data.get('target_date')) || null,
        priority: String(data.get('priority')),
      } })
      setNotice('Savings goal created.')
      setRefresh((value) => value + 1)
      formElement.reset()
    } catch (reason) { setError(messageOf(reason)) }
  }
  async function addContribution(goalId: string) {
    const amount = contribution[goalId]
    if (!amount || Number(amount) <= 0) return
    try {
      await apiClient.request(`/savings-goals/${goalId}/contributions`, { method: 'POST', body: { amount } })
      setContribution((current) => ({ ...current, [goalId]: '' }))
      setNotice('Contribution recorded as a savings allocation.')
      setRefresh((value) => value + 1)
    } catch (reason) { setError(messageOf(reason)) }
  }
  async function remove(goalId: string) {
    if (!window.confirm('Delete this savings goal and its contributions?')) return
    try { await apiClient.request(`/savings-goals/${goalId}`, { method: 'DELETE' }); setRefresh((value) => value + 1) }
    catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="Savings goals" description="Track savings allocations without counting them as regular spending." />
    {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
    <Panel><h2>Create a goal</h2><form className="workspace-form form-grid" onSubmit={create}>
      <label>Goal name<input name="name" required maxLength={100} /></label>
      <label>Target amount ({user?.base_currency})<input name="target_amount" type="number" min="0.01" step="0.01" required /></label>
      <label>Target date<input name="target_date" type="date" /></label>
      <label>Priority<select name="priority"><option value="medium">Medium</option><option value="high">High</option><option value="low">Low</option></select></label>
      <button className="primary-button"><Plus size={16} /> Create goal</button>
    </form></Panel>
    <Panel className="records-panel"><h2>Your goals</h2><LoadingOrError loading={loading} error="" empty={!loading && !goals.length} />
      <div className="record-grid">{goals.map((goal) => <article className="record-card" key={goal.id}><div className="record-card-head"><div><strong>{goal.name}</strong><span>{goal.status}</span></div><button aria-label={`Delete ${goal.name}`} onClick={() => void remove(goal.id)}><Trash2 size={15} /></button></div><div className="record-numbers"><span>Saved <b>{currency(goal.saved_amount, goal.currency)}</b></span><span>Target <b>{currency(goal.target_amount, goal.currency)}</b></span></div><div className="progress-bar"><span style={{ width: `${Math.min(100, Number(goal.progress_percent))}%` }} /></div><div className="record-foot">{Number(goal.progress_percent).toFixed(1)}% complete</div>{goal.status !== 'completed' && <div className="inline-form contribution-form"><input type="number" min="0.01" step="0.01" placeholder="Contribution amount" value={contribution[goal.id] ?? ''} onChange={(event) => setContribution((current) => ({ ...current, [goal.id]: event.target.value }))} /><button className="secondary-button" onClick={() => void addContribution(goal.id)}>Add contribution</button></div>}</article>)}</div>
    </Panel>
  </>
}

function TripsPage({ user }: { user: User | null }) {
  const [trips, setTrips] = useState<Trip[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  useEffect(() => { apiClient.request<Trip[]>('/trips').then(setTrips).catch((reason: unknown) => setError(messageOf(reason))).finally(() => setLoading(false)) }, [refresh])
  async function remove(trip: Trip) {
    if (!window.confirm(`Delete "${trip.name}"? Existing trip expenses will stay in your finance history.`)) return
    try { await apiClient.request(`/trips/${trip.id}`, { method: 'DELETE' }); setRefresh((value) => value + 1) }
    catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="My trips" description="Plan journeys, manage budgets, and track travel expenses." action={<Link className="primary-button" to="/trips/create"><Plus size={17} /> Create trip</Link>} />
    {error && <Alert>{error}</Alert>}<Panel><LoadingOrError loading={loading} error="" empty={!loading && !trips.length} /><div className="record-grid">{trips.map((trip) => <article className="record-card trip-record" key={trip.id}><div className="record-card-head"><div><strong>{trip.name}</strong><span>{trip.destination} · {trip.status}</span></div><button aria-label={`Delete ${trip.name}`} onClick={() => void remove(trip)}><Trash2 size={15} /></button></div><div className="record-numbers"><span>{new Date(trip.start_date).toLocaleDateString()} – {new Date(trip.end_date).toLocaleDateString()}</span><span>{trip.travelers} traveller{trip.travelers === 1 ? '' : 's'}</span></div><div className="record-numbers"><span>Spent <b>{currency(trip.spent_base_amount, trip.base_currency)}</b></span><span>Remaining <b>{currency(trip.remaining_base_amount, trip.base_currency)}</b></span></div><div className="progress-bar"><span style={{ width: `${Math.min(100, Number(trip.spent_base_amount) / Math.max(1, Number(trip.planned_budget)) * 100)}%` }} /></div><Link className="secondary-button" to={`/trips/${trip.id}`}>Open trip <ChevronRight size={15} /></Link></article>)}</div></Panel>
    <small className="workspace-footnote">All budgets display in account base currency ({user?.base_currency}) to keep totals comparable. Currency conversion is not implied when rates are unavailable.</small>
  </>
}

function TripFormPage({ user }: { user: User | null }) {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const data = new FormData(event.currentTarget)
    try {
      const trip = await apiClient.request<{ id: string }>('/trips', { method: 'POST', body: {
        name: String(data.get('name')),
        destination: String(data.get('destination')),
        departure_location: String(data.get('departure_location')),
        start_date: String(data.get('start_date')),
        end_date: String(data.get('end_date')),
        travelers: Number(data.get('travelers')),
        planned_budget: String(data.get('planned_budget')),
        currency: user?.base_currency ?? 'SGD',
      } })
      navigate(`/trips/${trip.id}`)
    } catch (reason) { setError(messageOf(reason)) }
    finally { setBusy(false) }
  }
  return <>
    <PageTitle title="Create a trip" description="Add dates, travellers, and a travel budget." />
    {error && <Alert>{error}</Alert>}<Panel><form className="workspace-form form-grid" onSubmit={create}>
      <label>Trip name<input name="name" required maxLength={100} /></label>
      <label>Destination<input name="destination" required maxLength={120} /></label>
      <label>Departure location<input name="departure_location" required maxLength={120} /></label>
      <label>Travellers<input name="travelers" type="number" min="1" max="50" defaultValue="1" required /></label>
      <label>Departure date<input name="start_date" type="date" required /></label>
      <label>Return date<input name="end_date" type="date" required /></label>
      <label>Planned budget ({user?.base_currency})<input name="planned_budget" type="number" min="0.01" step="0.01" required /></label>
      <div className="form-actions"><Link className="secondary-button" to="/trips">Cancel</Link><button className="primary-button" disabled={busy}>{busy ? 'Creating…' : 'Create trip'}</button></div>
    </form></Panel>
  </>
}

function TripDetailPage({ user, tripId }: { user: User | null; tripId: string }) {
  const [trip, setTrip] = useState<Trip | null>(null)
  const [expenses, setExpenses] = useState<Transaction[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [itinerary, setItinerary] = useState<{ content: Record<string, unknown> } | null>(null)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  useEffect(() => {
    Promise.all([
      apiClient.request<Trip>(`/trips/${tripId}`),
      apiClient.request<Transaction[]>(`/trips/${tripId}/expenses`),
      apiClient.request<Category[]>('/categories'),
    ]).then(([tripResult, expenseResult, categoryResult]) => { setTrip(tripResult); setExpenses(expenseResult); setCategories(categoryResult) })
      .catch((reason: unknown) => setError(messageOf(reason)))
    apiClient.request<{ content: Record<string, unknown> }>(`/trips/${tripId}/itinerary`)
      .then(setItinerary)
      .catch((reason: unknown) => {
        if (!(reason instanceof ApiError && reason.status === 404)) setError(messageOf(reason))
      })
  }, [tripId, refresh])
  async function addExpense(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    try {
      await apiClient.request(`/trips/${tripId}/expenses`, { method: 'POST', body: {
        kind: 'expense',
        amount: String(form.get('amount')),
        currency: user?.base_currency ?? 'SGD',
        description: String(form.get('description')),
        category: String(form.get('category')),
        payment_method: String(form.get('payment_method')),
      } })
      formElement.reset()
      setRefresh((value) => value + 1)
    } catch (reason) { setError(messageOf(reason)) }
  }
  if (error && !trip) return <><PageTitle title="Trip details" description="" /><Alert>{error}</Alert></>
  if (!trip) return <p className="workspace-muted" role="status">Loading trip…</p>
  return <>
    <PageTitle title={trip.name} description={`${trip.destination} · ${new Date(trip.start_date).toLocaleDateString()} – ${new Date(trip.end_date).toLocaleDateString()}`} action={<Link className="secondary-button" to="/trips"><ChevronLeft size={15} /> All trips</Link>} />
    {error && <Alert>{error}</Alert>}
    <section className="stat-grid trip-stats"><article className="stat-card"><div className="stat-top"><span>Trip budget</span></div><strong>{currency(trip.planned_budget, trip.currency)}</strong></article><article className="stat-card"><div className="stat-top"><span>Actual spending</span></div><strong>{currency(trip.spent_base_amount, trip.base_currency)}</strong></article><article className="stat-card"><div className="stat-top"><span>Remaining budget</span></div><strong>{currency(trip.remaining_base_amount, trip.base_currency)}</strong></article><article className="stat-card"><div className="stat-top"><span>Travellers</span></div><strong>{trip.travelers}</strong></article></section>
    <Panel><h2>Add travel expense</h2><p className="workspace-muted">Travel expenses are stored once in the transaction ledger and linked to this trip.</p><form className="workspace-form form-grid" onSubmit={addExpense}><label>Description<input name="description" required /></label><label>Amount ({user?.base_currency})<input name="amount" type="number" min="0.01" step="0.01" required /></label><label>Category<select name="category" required>{categories.filter((category) => category.kind === 'expense').map((category) => <option key={category.id} value={category.name}>{category.name}</option>)}</select></label><label>Payment method<select name="payment_method"><option value="other">Other</option><option value="cash">Cash</option><option value="credit_card">Credit card</option><option value="debit_card">Debit card</option><option value="digital_wallet">Digital wallet</option></select></label><button className="primary-button"><Plus size={16} /> Add expense</button></form></Panel>
    <Panel><h2>Trip expenses</h2>{expenses.length ? <div className="data-table-wrap"><table className="data-table"><thead><tr><th>Date</th><th>Description</th><th>Category</th><th>Amount</th></tr></thead><tbody>{expenses.map((item) => <tr key={item.id}><td>{new Date(item.occurred_at).toLocaleDateString()}</td><td>{item.description}</td><td>{item.category}</td><td>{currency(item.amount, item.currency)}</td></tr>)}</tbody></table></div> : <p className="workspace-muted">No trip expenses yet.</p>}</Panel>
    {itinerary && <Panel><h2>Saved itinerary</h2><p className="workspace-muted">AI-generated estimates are not live prices or availability.</p><pre className="plan-output">{JSON.stringify(itinerary.content, null, 2)}</pre></Panel>}
  </>
}

function TravelPlannerPage({ user }: { user: User | null }) {
  const planForm = useRef<HTMLFormElement>(null)
  const [plan, setPlan] = useState<Record<string, unknown> | null>(null)
  const [trips, setTrips] = useState<Trip[]>([])
  const [selectedTrip, setSelectedTrip] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    apiClient.request<Trip[]>('/trips')
      .then(setTrips)
      .catch((reason: unknown) => setError(messageOf(reason)))
  }, [])
  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setPlan(null)
    const data = new FormData(event.currentTarget)
    try {
      const result = await apiClient.request<Record<string, unknown>>('/ai/travel-plan', { method: 'POST', body: {
        departure_location: String(data.get('departure_location')),
        destination: String(data.get('destination')),
        start_date: String(data.get('start_date')),
        end_date: String(data.get('end_date')),
        travelers: Number(data.get('travelers')),
        budget: String(data.get('budget')),
        currency: user?.base_currency ?? 'SGD',
        preferences: String(data.get('preferences')).split(',').map((item) => item.trim()).filter(Boolean),
        accommodation_preferences: String(data.get('accommodation_preferences')),
      } })
      setPlan(result)
    } catch (reason) { setError(messageOf(reason)) }
    finally { setBusy(false) }
  }
  async function savePlan() {
    if (!plan || !selectedTrip) return
    try {
      await apiClient.request(`/trips/${selectedTrip}/itinerary`, { method: 'PUT', body: { content: plan, generated_by: 'gemini' } })
      setNotice('Itinerary saved to the selected trip.')
    } catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="AI travel planner" description="Create an itinerary with clearly labelled AI cost estimates." />
    {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
    <Panel><form ref={planForm} className="workspace-form form-grid" onSubmit={generate}><label>Departure location<input name="departure_location" required /></label><label>Destination<input name="destination" required /></label><label>Departure date<input name="start_date" type="date" required /></label><label>Return date<input name="end_date" type="date" required /></label><label>Travellers<input name="travelers" type="number" min="1" max="50" defaultValue="1" required /></label><label>Budget ({user?.base_currency})<input name="budget" type="number" min="0.01" step="0.01" required /></label><label>Preferences<input name="preferences" placeholder="food, nature, museums" /></label><label>Accommodation preference<input name="accommodation_preferences" placeholder="Quiet, central, family-friendly" /></label><button className="primary-button" disabled={busy}><Bot size={16} />{busy ? 'Generating…' : 'Generate itinerary'}</button></form></Panel>
    {plan && <Panel><div className="workspace-panel-heading"><div><h2>Generated itinerary</h2><p>This is an AI-generated estimate, not live travel pricing or availability.</p></div><button className="secondary-button" onClick={() => setPlan(null)}>Discard</button></div><pre className="plan-output">{JSON.stringify(plan, null, 2)}</pre><div className="inline-form"><select aria-label="Save itinerary to trip" value={selectedTrip} onChange={(event) => setSelectedTrip(event.target.value)}><option value="">Choose a trip to save</option>{trips.map((trip) => <option key={trip.id} value={trip.id}>{trip.name}</option>)}</select><button className="primary-button" disabled={!selectedTrip} onClick={() => void savePlan()}>Save itinerary</button><button className="secondary-button" disabled={busy} onClick={() => planForm.current?.requestSubmit()}>Regenerate</button></div></Panel>}
  </>
}

function ReceiptsPage({ user }: { user: User | null }) {
  const [draft, setDraft] = useState<{ id: string; extracted_data: Record<string, unknown> } | null>(null)
  const [receipts, setReceipts] = useState<Array<{ id: string; merchant: string | null; review_status: string; created_at: string }>>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const refresh = useCallback(() => apiClient.request<typeof receipts>('/receipts').then(setReceipts).catch((reason: unknown) => setError(messageOf(reason))), [])
  useEffect(() => { void refresh() }, [refresh])
  async function scan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const data = new FormData(event.currentTarget)
    try {
      const receipt = await apiClient.request<{ id: string; extracted_data: Record<string, unknown> }>('/receipts/scan', { method: 'POST', body: data })
      setDraft(receipt)
      await refresh()
    } catch (reason) { setError(messageOf(reason)) }
    finally { setBusy(false) }
  }
  async function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft) return
    const data = new FormData(event.currentTarget)
    try {
      await apiClient.request(`/receipts/${draft.id}/confirm`, { method: 'POST', body: {
        merchant: String(data.get('merchant')),
        occurred_at: new Date(`${String(data.get('date'))}T12:00:00`).toISOString(),
        amount: String(data.get('amount')),
        currency: String(data.get('currency')),
        category: String(data.get('category')),
        payment_method: String(data.get('payment_method')),
      } })
      setDraft(null)
      setNotice('Reviewed receipt saved as a transaction.')
      await refresh()
    } catch (reason) { setError(messageOf(reason)) }
  }
  const extracted = draft?.extracted_data ?? {}
  return <>
    <PageTitle title="Receipt scanner" description="Upload a receipt, review OCR output, then confirm before saving an expense." />
    {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
    <Panel><form className="upload-form" onSubmit={scan}><label>Receipt image<input type="file" name="file" accept="image/jpeg,image/png,image/webp" required /></label><p className="workspace-muted">JPEG, PNG, or WebP up to 8 MB. OCR output is a draft and is never saved as an expense before confirmation.</p><button className="primary-button" disabled={busy}>{busy ? 'Scanning…' : 'Upload and scan'}</button></form></Panel>
    {draft && <Panel><h2>Review extracted information</h2><form className="workspace-form form-grid" onSubmit={confirm}><label>Merchant<input name="merchant" required defaultValue={String(extracted.merchant ?? '')} /></label><label>Date<input name="date" type="date" required defaultValue={String(extracted.date_text ?? '').replaceAll('/', '-')} /></label><label>Total amount<input name="amount" type="number" min="0.01" step="0.01" required defaultValue={String(extracted.total_amount ?? '')} /></label><label>Currency<select name="currency" defaultValue={String(extracted.currency ?? user?.base_currency ?? 'SGD')}>{['SGD', 'LKR', 'USD', 'MYR', 'INR', 'EUR', 'GBP', 'AUD', 'THB', 'JPY'].map((code) => <option key={code}>{code}</option>)}</select></label><label>Tax (review only)<input readOnly value={String(extracted.tax_amount ?? 'Not detected')} /></label><label>Category<select name="category"><option>Other</option><option>Food</option><option>Transport</option><option>Shopping</option><option>Travel</option><option>Utilities</option></select></label><label>Payment method<select name="payment_method"><option value="other">Other</option><option value="cash">Cash</option><option value="credit_card">Credit card</option><option value="debit_card">Debit card</option></select></label><div className="form-actions"><button type="button" className="secondary-button" onClick={() => setDraft(null)}>Discard draft</button><button className="primary-button">Confirm and save expense</button></div></form><pre className="plan-output">{Array.isArray(extracted.items) ? (extracted.items as string[]).join('\n') : 'No item text detected.'}</pre></Panel>}
    <Panel><h2>Recent receipt scans</h2>{receipts.length ? <div className="data-table-wrap"><table className="data-table"><thead><tr><th>Merchant</th><th>Status</th><th>Scanned</th></tr></thead><tbody>{receipts.map((receipt) => <tr key={receipt.id}><td>{receipt.merchant ?? 'Unknown merchant'}</td><td>{receipt.review_status}</td><td>{new Date(receipt.created_at).toLocaleString()}</td></tr>)}</tbody></table></div> : <p className="workspace-muted">No receipts scanned.</p>}</Panel>
  </>
}

function AssistantPage() {
  const [answer, setAnswer] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setAnswer('')
    setError('')
    const data = new FormData(event.currentTarget)
    try {
      const result = await apiClient.request<{ answer: string }>('/ai/assistant', { method: 'POST', body: { question: String(data.get('question')) } })
      setAnswer(result.answer)
    } catch (reason) { setError(messageOf(reason)) }
    finally { setBusy(false) }
  }
  return <>
    <PageTitle title="AI financial assistant" description="Ask questions grounded in your verified account summary." />
    {error && <Alert>{error}</Alert>}<Panel><form className="workspace-form" onSubmit={ask}><label>Your question<textarea name="question" minLength={3} maxLength={1000} rows={4} required placeholder="How much did I spend this month?" /></label><button className="primary-button" disabled={busy}><Bot size={16} />{busy ? 'Thinking…' : 'Ask assistant'}</button></form></Panel>
    {answer && <Panel><h2>Assistant response</h2><p className="answer-text">{answer}</p><small className="workspace-footnote">Informational suggestions only, not guaranteed financial advice.</small></Panel>}
  </>
}

function ReportsPage() {
  const [report, setReport] = useState<{ year: number; currency: string; monthly: Array<{ month: string; income: string; expenses: string; net: string }>; category_spending: Array<{ category: string; amount: string }> } | null>(null)
  const [error, setError] = useState('')
  const [year, setYear] = useState(CURRENT_YEAR)
  useEffect(() => {
    apiClient.request<typeof report>(`/reports/summary?year=${year}`).then(setReport).catch((reason: unknown) => setError(messageOf(reason)))
  }, [year])
  async function download(path: string, name: string) {
    try { await apiClient.download(path, name) } catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="Reports" description="Annual income, expense, and category analytics from your records." />
    {error && <Alert>{error}</Alert>}<Panel><div className="workspace-toolbar"><label className="compact-label">Report year<select value={year} onChange={(event) => setYear(Number(event.target.value))}>{[year, year - 1, year - 2].map((item) => <option key={item}>{item}</option>)}</select></label><div className="button-row"><button className="secondary-button" onClick={() => void download(`/reports/transactions.csv?year=${year}`, `travelwallet-transactions-${year}.csv`)}>Export CSV</button><button className="primary-button" onClick={() => void download(`/reports/summary.pdf?year=${year}`, `travelwallet-report-${year}.pdf`)}>Download PDF</button></div></div>
      {report ? <><div className="data-table-wrap"><table className="data-table"><thead><tr><th>Month</th><th>Income</th><th>Expenses</th><th>Net savings</th></tr></thead><tbody>{report.monthly.map((month) => <tr key={month.month}><td>{month.month}</td><td>{currency(month.income, report.currency)}</td><td>{currency(month.expenses, report.currency)}</td><td>{currency(month.net, report.currency)}</td></tr>)}</tbody></table></div><h2>Expense categories</h2>{report.category_spending.length ? <div className="category-list">{report.category_spending.map((category) => <div key={category.category}><span>{category.category}</span><strong>{currency(category.amount, report.currency)}</strong></div>)}</div> : <p className="workspace-muted">No expenses in this reporting period.</p>}</> : !error && <p className="workspace-muted">Loading report…</p>}
    </Panel>
  </>
}

function NotificationsPage() {
  const [items, setItems] = useState<Notice[]>([])
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  useEffect(() => { apiClient.request<Notice[]>('/notifications').then(setItems).catch((reason: unknown) => setError(messageOf(reason))) }, [refresh])
  async function markRead(id: string) {
    try { await apiClient.request(`/notifications/${id}/read`, { method: 'PATCH' }); setRefresh((value) => value + 1) }
    catch (reason) { setError(messageOf(reason)) }
  }
  async function readAll() {
    try { await apiClient.request('/notifications/read-all', { method: 'POST' }); setRefresh((value) => value + 1) }
    catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="Notifications" description="Budget alerts, milestones, trip reminders, and activity." action={<button className="secondary-button" onClick={() => void readAll()}><Check size={15} /> Mark all read</button>} />
    {error && <Alert>{error}</Alert>}<Panel>{items.length ? items.map((item) => <article className={item.read_at ? 'notice-row read' : 'notice-row'} key={item.id}><div><strong>{item.title}</strong><p>{item.message}</p><small>{new Date(item.created_at).toLocaleString()}</small></div>{!item.read_at && <button className="secondary-button" onClick={() => void markRead(item.id)}>Mark read</button>}</article>) : <p className="workspace-muted">No notifications to display.</p>}</Panel>
  </>
}

function ProfilePage({ user }: { user: User | null }) {
  const { refreshProfile, signOut } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [passwordError, setPasswordError] = useState('')
  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    try {
      await apiClient.request('/users/me', { method: 'PATCH', body: { name: String(data.get('name')) } })
      await refreshProfile()
      setNotice('Profile updated.')
    } catch (reason) { setError(messageOf(reason)) }
  }
  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    try {
      await apiClient.request('/auth/change-password', { method: 'POST', body: { current_password: String(data.get('current_password')), new_password: String(data.get('new_password')) } })
      await signOut()
      navigate('/login', { replace: true })
    } catch (reason) { setPasswordError(messageOf(reason)) }
  }
  async function deleteAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!window.confirm('Permanently delete your account and all its data? This cannot be undone.')) return
    const data = new FormData(event.currentTarget)
    try {
      await apiClient.request('/users/me', { method: 'DELETE', body: { password: String(data.get('delete_password')) } })
      await signOut()
      navigate('/register', { replace: true })
    } catch (reason) { setError(messageOf(reason)) }
  }
  return <>
    <PageTitle title="Profile" description="Manage your personal information, password, and account." />
    {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
    <Panel><h2>Personal information</h2><form className="workspace-form form-grid" onSubmit={saveProfile}><label>Full name<input name="name" required minLength={2} maxLength={80} defaultValue={user?.name ?? ''} /></label><label>Email address<input value={user?.email ?? ''} readOnly /><small>Email address changes require a separate verification flow.</small></label><button className="primary-button">Save profile</button></form></Panel>
    <Panel><h2>Change password</h2>{passwordError && <Alert>{passwordError}</Alert>}<form className="workspace-form form-grid" onSubmit={changePassword}><label>Current password<input name="current_password" type="password" required /></label><label>New password<input name="new_password" type="password" minLength={12} required /></label><button className="secondary-button">Update password</button></form></Panel>
    <Panel className="danger-panel"><h2>Delete account</h2><p>This permanently removes your account and related records. Confirm your password to continue.</p><form className="inline-form" onSubmit={deleteAccount}><input name="delete_password" type="password" required placeholder="Account password" /><button className="danger-button">Delete my account</button></form></Panel>
  </>
}

function SettingsPage() {
  const [settings, setSettings] = useState<{ preferred_currency: string; theme: string; notifications_enabled: boolean; budget_alerts_enabled: boolean; trip_reminders_enabled: boolean } | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  useEffect(() => { apiClient.request<typeof settings>('/users/me/settings').then(setSettings).catch((reason: unknown) => setError(messageOf(reason))) }, [])
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    try {
      const result = await apiClient.request<NonNullable<typeof settings>>('/users/me/settings', { method: 'PATCH', body: {
        preferred_currency: String(data.get('preferred_currency')),
        theme: String(data.get('theme')),
        notifications_enabled: data.get('notifications_enabled') === 'on',
        budget_alerts_enabled: data.get('budget_alerts_enabled') === 'on',
        trip_reminders_enabled: data.get('trip_reminders_enabled') === 'on',
      } })
      setSettings(result)
      const resolvedTheme = result.theme === 'dark' ? 'dark' : 'light'
      localStorage.setItem('travelwallet-theme', resolvedTheme)
      document.documentElement.dataset.theme = resolvedTheme
      window.dispatchEvent(new CustomEvent('travelwallet-theme-change', { detail: { theme: resolvedTheme } }))
      setNotice('Preferences saved. Account values remain in base currency unless a conversion rate is explicitly supplied.')
    } catch (reason) { setError(messageOf(reason)) }
  }
  if (!settings && !error) return <p className="workspace-muted">Loading settings…</p>
  return <>
    <PageTitle title="Settings" description="Manage appearance, currency preference, and reminders." />
    {error && <Alert>{error}</Alert>}{notice && <Alert success>{notice}</Alert>}
    {settings && <Panel><form className="workspace-form" onSubmit={save}><label>Preferred currency<select name="preferred_currency" defaultValue={settings.preferred_currency}>{['SGD', 'LKR', 'USD', 'MYR', 'INR', 'EUR', 'GBP', 'AUD', 'THB', 'JPY'].map((code) => <option key={code}>{code}</option>)}</select><small>Preference only: foreign amounts are not converted without an exchange rate.</small></label><label>Theme<select name="theme" defaultValue={settings.theme}><option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option></select></label><label className="check-option"><input name="notifications_enabled" type="checkbox" defaultChecked={settings.notifications_enabled} /> In-app notifications</label><label className="check-option"><input name="budget_alerts_enabled" type="checkbox" defaultChecked={settings.budget_alerts_enabled} /> Budget alerts</label><label className="check-option"><input name="trip_reminders_enabled" type="checkbox" defaultChecked={settings.trip_reminders_enabled} /> Trip reminders</label><button className="primary-button">Save settings</button></form></Panel>}
  </>
}

function HelpPage() {
  return <><PageTitle title="Help & support" description="Guidance for using TravelWallet AI safely." /><Panel><h2>Account and privacy</h2><p>Only your authenticated account can access your financial records. Sign out on shared devices, use a unique password, and never share verification links.</p><h2>Financial data</h2><p>Transaction and budget figures are calculated from the records saved to your account. Currency conversions require an explicit exchange rate; do not treat AI itinerary costs as live prices.</p><h2>Service configuration</h2><p>If pages report that data is unavailable, confirm the backend is running and MongoDB connectivity is healthy. AI travel planning requires a server-side Gemini key; receipt OCR requires PaddleOCR models.</p><Link className="secondary-button" to="/settings">Open settings</Link></Panel></>
}

export function NotFoundPage() {
  return <main className="not-found"><span>404</span><h1>Page not found</h1><p>The page may have moved or the address may be incorrect.</p><Link className="primary-button" to="/dashboard">Back to dashboard</Link></main>
}
