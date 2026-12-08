import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  ArrowDownRight,
  ArrowLeftRight,
  ArrowUpRight,
  Bell,
  Bot,
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  FileBarChart,
  HelpCircle,
  Landmark,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  MoreHorizontal,
  PiggyBank,
  Plane,
  Plus,
  ReceiptText,
  Search,
  Settings,
  ShoppingBag,
  Sun,
  Users,
  WalletCards,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useAuth } from './auth/AuthContext'
import { ApiError, apiClient } from './lib/api'
import type { User } from './lib/api'
import './App.css'

const navigation = [
  { label: 'Overview', icon: LayoutDashboard, to: '/dashboard' },
  { label: 'Transactions', icon: ArrowLeftRight, to: '/transactions' },
  { label: 'Budgets', icon: WalletCards, to: '/budgets' },
  { label: 'Savings Goals', icon: PiggyBank, to: '/savings-goals' },
  { label: 'My Trips', icon: Plane, to: '/trips' },
  { label: 'AI Travel Planner', icon: MapPin, to: '/travel-planner' },
  { label: 'Receipts', icon: ReceiptText, to: '/receipts' },
  { label: 'AI Assistant', icon: Bot, to: '/ai-assistant' },
  { label: 'Reports', icon: FileBarChart, to: '/reports' },
]

interface DashboardSummary {
  currency: string
  month: string
  balance: string
  monthly_income: string
  monthly_expenses: string
  net_savings: string
  category_spending: Array<{ category: string; amount: string }>
  monthly_history: Array<{ month: string; income: string; expense: string }>
  recent_transactions: Array<{
    id: string
    kind: 'income' | 'expense'
    amount: string
    currency: string
    description: string
    category: string
  }>
}

interface TripSummary {
  id: string
  name: string
  destination: string
  start_date: string
  planned_budget: string
  spent_base_amount: string
  remaining_base_amount: string
  base_currency: string
}

const categoryColors = ['#0d9488', '#14b8a6', '#f59e0b', '#fb7185', '#94a3b8']
const currentDate = new Intl.DateTimeFormat(undefined, {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
}).format(new Date()).toUpperCase()

function formatMoney(value: string | number, code: string): string {
  return new Intl.NumberFormat(undefined, { style: 'currency', currency: code }).format(Number(value))
}

function getInitials(user: User): string {
  return user.name.split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase() ?? '').join('')
}

export default function App() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('travelwallet-theme') === 'dark')
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [trips, setTrips] = useState<TripSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [settingsReady, setSettingsReady] = useState(false)
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const categories = useMemo(
    () => (summary?.category_spending ?? []).map((category, index) => ({
      name: category.category,
      value: Number(category.amount),
      color: categoryColors[index % categoryColors.length],
    })),
    [summary],
  )

  useEffect(() => {
    let active = true
    Promise.all([
      apiClient.request<DashboardSummary>('/dashboard/summary'),
      apiClient.request<TripSummary[]>('/trips'),
      apiClient.request<{ theme?: string }>('/users/me/settings'),
    ]).then(([dashboard, tripList, settings]) => {
      if (!active) return
      setSummary(dashboard)
      setTrips(tripList)
      if (settings.theme === 'dark') setDarkMode(true)
      if (settings.theme === 'light') setDarkMode(false)
      setError('')
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof ApiError ? reason.message : 'Unable to load your account data.')
    }).finally(() => {
      if (active) {
        setLoading(false)
        setSettingsReady(true)
      }
    })
    return () => { active = false }
  }, [])

  useEffect(() => {
    document.documentElement.dataset.theme = darkMode ? 'dark' : 'light'
    localStorage.setItem('travelwallet-theme', darkMode ? 'dark' : 'light')
    if (settingsReady) {
      apiClient.request('/users/me/settings', { method: 'PATCH', body: { theme: darkMode ? 'dark' : 'light' } })
        .catch(() => undefined)
    }
  }, [darkMode, settingsReady])

  async function logout() {
    await signOut().catch(() => undefined)
    navigate('/login', { replace: true })
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    navigate(`/transactions?search=${encodeURIComponent(String(data.get('search') ?? ''))}`)
  }

  const baseCurrency = summary?.currency ?? user?.base_currency ?? 'SGD'
  const chartData = summary?.monthly_history.map((item) => ({
    month: item.month.slice(5),
    income: Number(item.income),
    expense: Number(item.expense),
  })) ?? []
  const recentTrips = [...trips].filter((trip) => new Date(trip.start_date) >= new Date()).sort(
    (left, right) => left.start_date.localeCompare(right.start_date),
  )
  const nextTrip = recentTrips[0]

  return (
    <div className={darkMode ? 'app dark' : 'app'}>
      <aside className={sidebarCollapsed ? 'sidebar collapsed' : 'sidebar'}>
        <div className="brand"><div className="brand-mark"><Plane size={21} strokeWidth={2.4} /></div><div className="brand-copy"><strong>TravelWallet</strong><span>AI</span></div></div>
        <button className="collapse-button" onClick={() => setSidebarCollapsed(!sidebarCollapsed)} aria-label="Collapse sidebar">{sidebarCollapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}</button>
        <nav className="nav-list" aria-label="Main navigation">
          {navigation.map(({ label, icon: Icon, to }) => <NavLink className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'} key={label} to={to} title={label} onClick={() => setMobileNavOpen(false)}><Icon size={19} /><span>{label}</span></NavLink>)}
        </nav>
        <div className="sidebar-bottom">
          <NavLink className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'} to="/settings"><Settings size={19} /><span>Settings</span></NavLink>
          <NavLink className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'} to="/help"><HelpCircle size={19} /><span>Help & Support</span></NavLink>
          <NavLink className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'} to="/profile"><span className="profile-link-text">Profile</span></NavLink>
          <div className="sidebar-profile"><div className="avatar">{user ? getInitials(user) : ''}</div><div className="profile-copy"><strong>{user?.name}</strong><span>{user?.email}</span></div><button aria-label="Sign out" onClick={logout}><LogOut size={17} /></button></div>
        </div>
      </aside>
      {mobileNavOpen && <button className="mobile-overlay" aria-label="Close menu" onClick={() => setMobileNavOpen(false)} />}
      <main className="main">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMobileNavOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
          <form className="search-box" onSubmit={search}><Search size={18} /><input aria-label="Search transactions" name="search" placeholder="Search anything..." /><kbd>⌘ K</kbd></form>
          <div className="top-actions">
            <button className="theme-button" onClick={() => setDarkMode(!darkMode)} aria-label="Toggle theme"><Sun size={18} /></button>
            <button className="icon-button" aria-label="Notifications" onClick={() => navigate('/notifications')}><Bell size={19} /></button>
            <button className="currency-button" title="Account base currency" onClick={() => navigate('/settings')}>{baseCurrency}<ChevronDown size={15} /></button>
          </div>
        </header>
        <div className="content">
          {loading && <div className="panel data-state" role="status">Loading your secure account data…</div>}
          {!loading && error && <div className="panel data-state error-state" role="alert"><strong>Dashboard data is unavailable.</strong><p>{error}</p><button className="primary-button" onClick={() => window.location.reload()}>Retry</button></div>}
          {!loading && !error && summary && (
            <>
              <section className="page-heading"><div><p className="eyebrow">{currentDate}</p><h1>Good morning, {user?.name.split(' ')[0]}</h1><p className="subtitle">Here's what's happening with your finances today.</p></div><div className="heading-actions"><div className="secondary-button"><CalendarDays size={16} /> {summary.month}</div><button className="primary-button" onClick={() => navigate('/transactions?new=1')}><Plus size={17} /> Add transaction</button></div></section>
              <section className="stat-grid">
                <article className="stat-card"><div className="stat-top"><span>Total balance</span><MoreHorizontal size={18} /></div><strong>{formatMoney(summary.balance, baseCurrency)}</strong><div className="stat-change"><span>All recorded transactions</span></div></article>
                <article className="stat-card"><div className="stat-top"><span>Monthly income</span><div className="stat-icon green"><ArrowDownRight size={17} /></div></div><strong>{formatMoney(summary.monthly_income, baseCurrency)}</strong><div className="stat-change"><span>{summary.month}</span></div></article>
                <article className="stat-card"><div className="stat-top"><span>Monthly expenses</span><div className="stat-icon coral"><ArrowUpRight size={17} /></div></div><strong>{formatMoney(summary.monthly_expenses, baseCurrency)}</strong><div className="stat-change"><span>{summary.month}</span></div></article>
                <article className="stat-card"><div className="stat-top"><span>Net savings</span><div className="stat-icon amber"><PiggyBank size={17} /></div></div><strong>{formatMoney(summary.net_savings, baseCurrency)}</strong><div className="stat-change"><span>Income less expenses</span></div></article>
              </section>
              <section className="dashboard-grid">
                <article className="panel spending-panel"><div className="panel-header"><div><h2>Cash flow</h2><p>Income and expenses over the last seven months</p></div></div><div className="legend"><span><i className="income-dot" />Income</span><span><i className="expense-dot" />Expenses</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}><defs><linearGradient id="incomeFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#0d9488" stopOpacity={0.18} /><stop offset="100%" stopColor="#0d9488" stopOpacity={0} /></linearGradient></defs><CartesianGrid strokeDasharray="4 4" vertical={false} stroke="#e9eef2" /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#94a3b8', fontSize: 12 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: '#94a3b8', fontSize: 12 }} /><Tooltip formatter={(value) => formatMoney(Number(value), baseCurrency)} /><Area type="monotone" dataKey="income" stroke="#0d9488" strokeWidth={2.5} fill="url(#incomeFill)" /><Area type="monotone" dataKey="expense" stroke="#f59e0b" strokeWidth={2} fill="transparent" /></AreaChart></ResponsiveContainer></div></article>
                <article className="panel category-panel"><div className="panel-header"><div><h2>Spending by category</h2><p>{summary.month}</p></div></div>{categories.length ? <><div className="donut-wrap"><ResponsiveContainer width="100%" height={210}><PieChart><Pie data={categories} dataKey="value" innerRadius={62} outerRadius={82} paddingAngle={3} stroke="none">{categories.map((entry) => <Cell key={entry.name} fill={entry.color} />)}</Pie><Tooltip formatter={(value) => formatMoney(Number(value), baseCurrency)} /></PieChart></ResponsiveContainer><div className="donut-center"><strong>{formatMoney(categories.reduce((sum, item) => sum + item.value, 0), baseCurrency)}</strong><span>Total expenses</span></div></div><div className="category-list">{categories.slice(0, 4).map((category) => <div key={category.name}><span><i style={{ background: category.color }} />{category.name}</span><strong>{formatMoney(category.value, baseCurrency)}</strong></div>)}</div></> : <p className="empty-copy">No expenses recorded this month.</p>}</article>
              </section>
              <section className="bottom-grid">
                <article className="panel transactions-panel"><div className="panel-header"><div><h2>Recent transactions</h2><p>Your latest account activity</p></div><Link className="text-button" to="/transactions">View all <ChevronRight size={15} /></Link></div><div className="transaction-list">{summary.recent_transactions.length ? summary.recent_transactions.map((transaction) => {const Icon = transaction.kind === 'income' ? Landmark : transaction.category.toLowerCase().includes('travel') ? Plane : ShoppingBag; const isIncome = transaction.kind === 'income'; return <div className="transaction" key={transaction.id}><div className={`transaction-icon ${isIncome ? 'green' : 'teal'}`}><Icon size={18} /></div><div className="transaction-copy"><strong>{transaction.description}</strong><span>{transaction.category}</span></div><strong className={isIncome ? 'amount positive-amount' : 'amount'}>{isIncome ? '+' : '−'}{formatMoney(transaction.amount, transaction.currency)}</strong></div>}) : <p className="empty-copy">Your transactions will appear here after you add them.</p>}</div></article>
                <article className="panel trip-panel"><div className="panel-header"><div><h2>Upcoming trip</h2><p>{nextTrip?.name ?? 'Your travel plans'}</p></div><Link className="text-button" to="/trips">View trips <ChevronRight size={15} /></Link></div>{nextTrip ? <div className="trip-card"><div className="trip-image"><div className="trip-overlay"><span><MapPin size={13} /> {nextTrip.destination}</span><strong>{new Date(nextTrip.start_date).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}</strong><small>departure date</small></div></div><div className="trip-details"><div><span>Trip budget</span><strong>{formatMoney(nextTrip.planned_budget, nextTrip.base_currency)}</strong></div><div><span>Spent</span><strong>{formatMoney(nextTrip.spent_base_amount, nextTrip.base_currency)}</strong></div><div className="progress-bar"><span style={{ width: `${Math.min(100, Number(nextTrip.spent_base_amount) / Math.max(1, Number(nextTrip.planned_budget)) * 100)}%` }} /></div><div className="trip-footer"><span>{formatMoney(nextTrip.remaining_base_amount, nextTrip.base_currency)} remaining</span><span><Users size={13} /> Trip</span></div></div></div> : <p className="empty-copy">No upcoming trips. <Link to="/trips/create">Plan a trip</Link></p>}</article>
              </section>
              <p className="dashboard-date">Today · {currentDate.toLowerCase()}</p>
            </>
          )}
        </div>
      </main>
    </div>
  )
}
