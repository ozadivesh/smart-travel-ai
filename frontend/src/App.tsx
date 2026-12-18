import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Navigate, NavLink, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowRight, BadgeIndianRupee, CalendarDays, ChevronRight, Compass,
  Heart, LogOut, MapPin, Menu, Search, Sparkles, Star,
  Luggage, Trash2, UserRound, X,
} from 'lucide-react'
import { apiRequest } from './api'
import { useAuth } from './useAuth'

import './styles.css'

interface Destination {
  id: number
  name: string
  country?: string
  region?: string
  description?: string
  image_url?: string
  interests?: string
  estimated_cost?: number
  best_time?: string
  latitude?: number
  longitude?: number
  rating?: number
  attractions?: string[]
  score?: number
  match_reason?: string
}

interface SavedTrip {
  id: number
  title: string
  destination: string
  trip_date: string
  itinerary_id?: number
}

interface ItineraryDay {
  day: number
  date: string
  morning: any
  afternoon: any
  evening: any
  transport: any
  estimated_expense: number
}

interface Itinerary {
  id?: number
  title: string
  destination: string
  start: string
  duration: number
  travelers: number
  budget: number
  transportation: string
  interests: string[]
  days: ItineraryDay[]
  costs?: any
  budget_status?: string
  warnings?: string[]
  ml_destination_ranking?: any
}

const interestOptions = ['Nature', 'Adventure', 'Beaches', 'Historical places', 'Mountains', 'Wildlife', 'Food and culture', 'Shopping', 'Nightlife', 'Family tourism']

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <PageLoading />
  return user ? children : <Navigate to="/login" replace />
}

function PageLoading() {
  return (
    <div className="page-loading"><div className="loader" /><p>Loading SmartTrip AI...</p></div>
  )
}

function Navbar() {
  const [open, setOpen] = useState(false)
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    setOpen(false)
    navigate('/login')
  }

  return (
    <header className="navbar">
      <NavLink className="brand" to="/" onClick={() => setOpen(false)}>
        <span className="brand-mark"><Compass size={21} /></span>
        <span>SmartTrip <b>AI</b></span>
      </NavLink>
      <button className="menu-button" type="button" aria-label="Toggle navigation" onClick={() => setOpen(!open)}>
        {open ? <X /> : <Menu />}
      </button>
      <nav className={open ? 'nav-links open' : 'nav-links'}>
        <NavLink to="/destinations" onClick={() => setOpen(false)}>Destinations</NavLink>
        {user && <NavLink to="/recommendations" onClick={() => setOpen(false)}>Recommendations</NavLink>}
        {user && <NavLink to="/itinerary" onClick={() => setOpen(false)}>Plan a trip</NavLink>}
        {user && <NavLink to="/budget" onClick={() => setOpen(false)}>Budget</NavLink>}
        {user && <NavLink to="/saved-trips" onClick={() => setOpen(false)}>Saved trips</NavLink>}
        {user ? (
          <div className="nav-user">
            <NavLink className="profile-link" to="/profile" onClick={() => setOpen(false)}><UserRound size={17} />{user.name}</NavLink>
            <button className="icon-button" type="button" aria-label="Log out" onClick={handleLogout}><LogOut size={17} /></button>
          </div>
        ) : (
          <div className="nav-actions">
            <NavLink className="nav-login" to="/login" onClick={() => setOpen(false)}>Log in</NavLink>
            <NavLink className="button button-primary button-small" to="/register" onClick={() => setOpen(false)}>Get started</NavLink>
          </div>
        )}
      </nav>
    </header>
  )
}

function Footer() {
  return (
    <footer className="footer">
      <div className="brand footer-brand"><span className="brand-mark"><Compass size={20} /></span><span>SmartTrip <b>AI</b></span></div>
      <p>Thoughtful journeys, personalized for you.</p>
      <NavLink to="/destinations">Explore destinations <ArrowRight size={16} /></NavLink>
    </footer>
  )
}

function LandingPage() {
  const [destinations, setDestinations] = useState<Destination[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    apiRequest('/api/destinations?limit=3')
      .then(setDestinations)
      .catch(() => setDestinations([]))
      .finally(() => setLoading(false))
  }, [])

  const searchDestinations = (event: FormEvent) => {
    event.preventDefault()
    navigate(`/destinations${search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ''}`)
  }

  return (
    <>
      <main>
        <section className="hero-section">
          <div className="hero-overlay" />
          <div className="hero-content">
            <div className="eyebrow"><Sparkles size={15} /> AI-powered travel planning</div>
            <h1>Discover a journey that feels <em>made for you.</em></h1>
            <p>Plan remarkable trips with personalized recommendations, smarter itineraries and real destination data.</p>
            <form className="hero-search" onSubmit={searchDestinations}>
              <MapPin size={20} />
              <input value={search} onChange={event => setSearch(event.target.value)} placeholder="Where do you want to go?" />
              <button className="button button-primary" type="submit">Explore <Search size={17} /></button>
            </form>
          </div>
        </section>

        <section className="section">
          <div className="section-heading">
            <div><span className="section-kicker">Handpicked for discovery</span><h2>Popular destinations</h2></div>
            <NavLink className="text-link" to="/destinations">View all <ChevronRight size={17} /></NavLink>
          </div>
          {loading ? <div className="card-grid"><CardSkeleton /><CardSkeleton /><CardSkeleton /></div> :
            <div className="card-grid">
              {destinations.map(destination => <DestinationCard key={destination.id} destination={destination} />)}
            </div>
          }
        </section>

        <section className="feature-band">
          <div className="feature-intro"><span className="section-kicker">The SmartTrip way</span><h2>Everything you need to travel well.</h2></div>
          <div className="feature-grid">
            <article><Sparkles /><h3>Personalized picks</h3><p>Recommendations shaped by your interests, budget and travel style.</p></article>
            <article><CalendarDays /><h3>Ready-made itineraries</h3><p>Detailed day plans with attractions, meals and estimated costs.</p></article>
            <article><BadgeIndianRupee /><h3>Clear trip budgets</h3><p>Plan confidently with transparent estimates for every part of your trip.</p></article>
          </div>
        </section>

        <section className="section cta-section">
          <div><span className="section-kicker">Your next story starts here</span><h2>Where will you go next?</h2></div>
          <NavLink className="button button-light" to="/register">Plan my trip <ArrowRight size={18} /></NavLink>
        </section>
      </main>
      <Footer />
    </>
  )
}

function CardSkeleton() {
  return <div className="destination-card skeleton"><div /><div className="skeleton-line" /><div className="skeleton-line short" /></div>
}

function DestinationCard({ destination, onSave }: { destination: Destination; onSave?: (destination: Destination) => void }) {
  const navigate = useNavigate()
  const image = destination.image_url || 'https://images.unsplash.com/photo-1488646953014-85cb44e25828?auto=format&fit=crop&w=1000&q=85'

  const openDetail = () => {
    apiRequest(`/api/interactions`, {
      method: 'POST',
      body: JSON.stringify({ destination_id: destination.id, interaction_type: 'click' }),
    }).catch(() => undefined)
    navigate(`/destinations/${destination.id}`)
  }

  return (
    <article className="destination-card">
      <button className="card-image" type="button" onClick={openDetail}>
        <img src={image} alt={destination.name} />
        {destination.rating && <span className="rating"><Star size={14} fill="currentColor" /> {destination.rating}</span>}
      </button>
      <div className="card-content">
        <div>
          <span className="location"><MapPin size={14} /> {destination.region || destination.country || 'India'}</span>
          <h3>{destination.name}</h3>
        </div>
        {onSave && <button className="save-button" type="button" aria-label={`Save ${destination.name}`} onClick={() => onSave(destination)}><Heart size={18} /></button>}
      </div>
      {destination.description && <p className="card-description">{destination.description}</p>}
      {destination.estimated_cost !== undefined && <div className="card-footer"><span>From</span><strong>₹{Number(destination.estimated_cost).toLocaleString('en-IN')}</strong></div>}
      {destination.match_reason && <p className="match-reason">{destination.match_reason}</p>}
    </article>
  )
}

function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { login, register, user } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (user) return <Navigate to="/dashboard" replace />

  const submitForm = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      if (mode === 'register') await register(name, email, password)
      else await login(email, password)
      navigate('/dashboard')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-layout">
      <section className="auth-visual">
        <NavLink className="brand auth-brand" to="/"><span className="brand-mark"><Compass size={21} /></span><span>SmartTrip <b>AI</b></span></NavLink>
        <div className="auth-quote"><span className="section-kicker">Go somewhere memorable</span><h1>Your next great journey starts with a plan.</h1></div>
      </section>
      <section className="auth-panel">
        <div className="auth-form-wrap">
          <span className="section-kicker">{mode === 'login' ? 'Welcome back' : 'Create your account'}</span>
          <h2>{mode === 'login' ? 'Log in to SmartTrip' : 'Start planning smarter'}</h2>
          {error && <div className="alert alert-error">{error}</div>}
          <form onSubmit={submitForm} className="form-stack">
            {mode === 'register' && <label>Full name<input value={name} onChange={event => setName(event.target.value)} required minLength={2} placeholder="Your name" /></label>}
            <label>Email address<input type="email" value={email} onChange={event => setEmail(event.target.value)} required placeholder="you@example.com" /></label>
            <label>Password<input type="password" value={password} onChange={event => setPassword(event.target.value)} required minLength={6} placeholder="At least 6 characters" /></label>
            <button className="button button-primary button-full" disabled={submitting} type="submit">{submitting ? 'Please wait...' : mode === 'login' ? 'Log in' : 'Create account'} <ArrowRight size={18} /></button>
          </form>
          <p className="auth-switch">{mode === 'login' ? 'New to SmartTrip?' : 'Already have an account?'} <NavLink to={mode === 'login' ? '/register' : '/login'}>{mode === 'login' ? 'Create account' : 'Log in'}</NavLink></p>
        </div>
      </section>
    </main>
  )
}

function Dashboard() {
  const { user } = useAuth()
  const [trips, setTrips] = useState<SavedTrip[]>([])
  const [itineraries, setItineraries] = useState<Itinerary[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([apiRequest('/api/trips'), apiRequest('/api/itineraries')])
      .then(([tripData, itineraryData]) => { setTrips(tripData); setItineraries(itineraryData) })
      .catch(() => undefined)
      .finally(() => setLoading(false))
  }, [])

  return (
    <main className="app-page">
      <div className="dashboard-hero">
        <div><span className="section-kicker">Your travel space</span><h1>Good to see you, {user?.name.split(' ')[0]}.</h1><p>Continue planning or discover somewhere new.</p></div>
        <NavLink className="button button-primary" to="/itinerary"><Sparkles size={17} /> Plan a new trip</NavLink>
      </div>
      {loading ? <PageLoading /> : <>
        <div className="stat-grid">
          <article><Luggage /><span>Saved trips</span><strong>{trips.length}</strong></article>
          <article><CalendarDays /><span>Itineraries</span><strong>{itineraries.length}</strong></article>
          <article><Compass /><span>Destinations</span><strong>5</strong></article>
        </div>
        <section className="dashboard-section">
          <div className="section-heading"><div><span className="section-kicker">Recent plans</span><h2>Your itineraries</h2></div><NavLink className="text-link" to="/itinerary">Create new <ChevronRight size={16} /></NavLink></div>
          {itineraries.length ? <div className="trip-list">{itineraries.slice(0, 4).map(item => <NavLink key={item.id} className="trip-row" to={`/itineraries/${item.id}`}><span className="trip-icon"><MapPin /></span><div><h3>{item.title}</h3><p>{item.destination} · {item.duration} days</p></div><ChevronRight /></NavLink>)}</div> : <EmptyState icon={<CalendarDays />} title="No itineraries yet" text="Build your first day-by-day SmartTrip plan." action="Create itinerary" to="/itinerary" />}
        </section>
      </>}
    </main>
  )
}

function EmptyState({ icon, title, text, action, to }: { icon: React.ReactNode; title: string; text: string; action: string; to: string }) {
  return <div className="empty-state"><span>{icon}</span><h3>{title}</h3><p>{text}</p><NavLink className="button button-primary" to={to}>{action}</NavLink></div>
}

function DestinationsPage() {
  const { user } = useAuth()
  const [destinations, setDestinations] = useState<Destination[]>([])
  const [search, setSearch] = useState(new URLSearchParams(window.location.search).get('search') || '')
  const [category, setCategory] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saveMessage, setSaveMessage] = useState('')

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams()
      if (search) params.set('search', search)
      if (category) params.set('category', category)
      params.set('limit', '20')
      setDestinations(await apiRequest(`/api/destinations?${params.toString()}`))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load destinations')
    } finally {
      setLoading(false)
    }
  }, [search, category])

  useEffect(() => { load() }, [load])

  const saveDestination = async (destination: Destination) => {
    setSaveMessage('')
    try {
      await apiRequest('/api/trips', {
        method: 'POST',
        body: JSON.stringify({ title: `${destination.name} trip`, destination: destination.name, trip_date: '' }),
      })
      setSaveMessage(`${destination.name} saved to your trips.`)
    } catch (err) {
      setSaveMessage(err instanceof Error ? err.message : 'Unable to save destination')
    }
  }

  return (
    <main className="app-page">
      <div className="page-heading"><div><span className="section-kicker">Explore India</span><h1>Find your next destination</h1></div></div>
      <form className="filter-bar" onSubmit={event => { event.preventDefault(); setLoading(true); setError(''); load() }}>
        <div className="search-field"><Search size={18} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search destinations" /></div>
        <select value={category} onChange={event => setCategory(event.target.value)}><option value="">All interests</option>{interestOptions.map(option => <option key={option}>{option}</option>)}</select>
        <button className="button button-primary" type="submit">Search</button>
      </form>
      {saveMessage && <div className="alert">{saveMessage}</div>}
      {error && <div className="alert alert-error">{error}</div>}
      {loading ? <div className="card-grid"><CardSkeleton /><CardSkeleton /><CardSkeleton /></div> : <div className="card-grid destination-grid">{destinations.map(destination => <DestinationCard key={destination.id} destination={destination} onSave={user ? saveDestination : undefined} />)}</div>}
    </main>
  )
}

function DestinationDetail() {
  const { id } = useParams()
  const [destination, setDestination] = useState<Destination | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    apiRequest(`/api/destinations/${id}`)
      .then(setDestination)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <PageLoading />
  if (error) return <main className="app-page"><div className="alert alert-error">{error}</div></main>
  if (!destination) return null

  const image = destination.image_url || 'https://images.unsplash.com/photo-1488646953014-85cb44e25828?auto=format&fit=crop&w=1600&q=85'

  return (
    <main className="detail-page">
      <section className="detail-hero"><img src={image} alt={destination.name} /><div className="detail-overlay" /><div className="detail-title"><span className="location"><MapPin size={15} /> {destination.region}, {destination.country}</span><h1>{destination.name}</h1><div className="detail-rating"><Star size={16} fill="currentColor" /> {destination.rating}</div></div></section>
      <section className="detail-content">
        <div className="detail-main"><span className="section-kicker">About this destination</span><h2>Travel the extraordinary</h2><p>{destination.description}</p><h3>Popular attractions</h3><div className="tag-list">{destination.attractions?.map(attraction => <span key={attraction}>{attraction}</span>)}</div></div>
        <aside className="booking-card"><span>Estimated starting cost</span><strong>₹{Number(destination.estimated_cost || 0).toLocaleString('en-IN')}</strong><p><CalendarDays size={16} /> Best time: {destination.best_time || 'Seasonal'}</p><button className="button button-primary button-full" type="button" onClick={() => navigate('/itinerary', { state: { destination: destination.name } })}>Plan this trip <ArrowRight size={17} /></button></aside>
      </section>
    </main>
  )
}

function RecommendationsPage() {
  const { user } = useAuth()
  const [form, setForm] = useState({ starting_location: '', budget: 20000, duration: 4, travelers: 2, interests: [] as string[], travel_style: 'Balanced', weather: 'Any', limit: 5 })
  const [results, setResults] = useState<Destination[]>([])
  const [method, setMethod] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const toggleInterest = (interest: string) => setForm(current => ({ ...current, interests: current.interests.includes(interest) ? current.interests.filter(item => item !== interest) : [...current.interests, interest] }))

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true); setError('')
    try {
      const data = await apiRequest('/api/recommendations/personalized', { method: 'POST', body: JSON.stringify(form) })
      setResults(data.results || []); setMethod(data.method || '')
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to generate recommendations') }
    finally { setLoading(false) }
  }

  return (
    <main className="app-page">
      <div className="page-heading"><div><span className="section-kicker">Smart picks for {user?.name}</span><h1>Personalized recommendations</h1><p>Choose your travel preferences and let SmartTrip rank destinations.</p></div></div>
      <div className="recommendation-layout">
        <form className="panel-form" onSubmit={submit}>
          <h2>Travel preferences</h2>
          <label>Starting location<input required value={form.starting_location} onChange={event => setForm({ ...form, starting_location: event.target.value })} placeholder="Your city" /></label>
          <div className="field-grid"><label>Total budget (₹)<input required type="number" min="1" value={form.budget} onChange={event => setForm({ ...form, budget: Number(event.target.value) })} /></label><label>Duration (days)<input required type="number" min="1" max="30" value={form.duration} onChange={event => setForm({ ...form, duration: Number(event.target.value) })} /></label></div>
          <div className="field-grid"><label>Travellers<input required type="number" min="1" max="20" value={form.travelers} onChange={event => setForm({ ...form, travelers: Number(event.target.value) })} /></label><label>Travel style<select value={form.travel_style} onChange={event => setForm({ ...form, travel_style: event.target.value })}><option>Balanced</option><option>Adventure</option><option>Relaxed</option><option>Luxury</option></select></label></div>
          <label>Interests</label><div className="interest-grid">{interestOptions.map(interest => <button type="button" className={form.interests.includes(interest) ? 'interest active' : 'interest'} key={interest} onClick={() => toggleInterest(interest)}>{interest}</button>)}</div>
          <button className="button button-primary button-full" disabled={loading} type="submit">{loading ? 'Ranking destinations...' : 'Find recommendations'} <Sparkles size={18} /></button>
          {error && <div className="alert alert-error">{error}</div>}
        </form>
        <section className="recommendation-results"><div className="result-header"><span>{method || 'ML-ranked destination results'}</span><strong>{results.length} matches</strong></div>{loading ? <div className="card-grid"><CardSkeleton /><CardSkeleton /></div> : results.length ? <div className="card-grid recommendation-grid">{results.map(destination => <DestinationCard key={destination.id} destination={destination} />)}</div> : <EmptyState icon={<Sparkles />} title="Ready to discover" text="Complete your preferences to receive personalized matches." action="View destinations" to="/destinations" />}</section>
      </div>
    </main>
  )
}

function ItineraryPage() {
  const state = window.history.state?.usr as { destination?: string } | undefined
  const [form, setForm] = useState({ starting_location: '', destination: state?.destination || '', departure_date: '', return_date: '', budget: 30000, travelers: 2, interests: [] as string[], transportation: 'Mixed' })
  const [itinerary, setItinerary] = useState<Itinerary | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  const toggleInterest = (interest: string) => setForm(current => ({ ...current, interests: current.interests.includes(interest) ? current.interests.filter(item => item !== interest) : [...current.interests, interest] }))

  const generate = async (event: FormEvent) => {
    event.preventDefault(); setLoading(true); setError(''); setSaved(false)
    try {
      const data = await apiRequest('/api/itinerary/generate', { method: 'POST', body: JSON.stringify(form) })
      setItinerary(data)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to generate itinerary') }
    finally { setLoading(false) }
  }

  const saveTrip = async () => {
    if (!itinerary) return
    try {
      await apiRequest('/api/trips', { method: 'POST', body: JSON.stringify({ title: itinerary.title, destination: itinerary.destination, trip_date: itinerary.days[0]?.date || '', itinerary_id: itinerary.id }) })
      setSaved(true)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to save trip') }
  }

  return (
    <main className="app-page">
      <div className="page-heading"><div><span className="section-kicker">AI itinerary builder</span><h1>Shape your perfect trip</h1><p>Get a day-by-day plan built from real destinations and attractions.</p></div></div>
      <div className="itinerary-layout">
        <form className="panel-form itinerary-form" onSubmit={generate}>
          <h2>Trip details</h2>
          <label>Starting location<input required value={form.starting_location} onChange={event => setForm({ ...form, starting_location: event.target.value })} placeholder="Your city" /></label>
          <label>Destination<input required value={form.destination} onChange={event => setForm({ ...form, destination: event.target.value })} placeholder="Hampi, Goa, Manali..." /></label>
          <div className="field-grid"><label>Departure<input required type="date" value={form.departure_date} onChange={event => setForm({ ...form, departure_date: event.target.value })} /></label><label>Return<input required type="date" value={form.return_date} onChange={event => setForm({ ...form, return_date: event.target.value })} /></label></div>
          <div className="field-grid"><label>Budget (₹)<input required type="number" min="1" value={form.budget} onChange={event => setForm({ ...form, budget: Number(event.target.value) })} /></label><label>Travellers<input required type="number" min="1" max="20" value={form.travelers} onChange={event => setForm({ ...form, travelers: Number(event.target.value) })} /></label></div>
          <label>Transportation<select value={form.transportation} onChange={event => setForm({ ...form, transportation: event.target.value })}><option>Mixed</option><option>Train</option><option>Bus</option><option>Car</option><option>Flight</option></select></label>
          <label>Interests</label><div className="interest-grid">{interestOptions.map(interest => <button type="button" className={form.interests.includes(interest) ? 'interest active' : 'interest'} key={interest} onClick={() => toggleInterest(interest)}>{interest}</button>)}</div>
          <button className="button button-primary button-full" disabled={loading} type="submit">{loading ? 'Building itinerary...' : 'Generate itinerary'} <Sparkles size={18} /></button>
          {error && <div className="alert alert-error">{error}</div>}
        </form>
        <section className="itinerary-output">{itinerary ? <ItineraryDisplay itinerary={itinerary} onSave={saveTrip} saved={saved} /> : <EmptyState icon={<CalendarDays />} title="Your plan is waiting" text="Enter trip details to create a complete day-by-day itinerary." action="Start with a destination" to="/destinations" />}</section>
      </div>
    </main>
  )
}

function ItineraryDisplay({ itinerary, onSave, saved }: { itinerary: Itinerary; onSave: () => void; saved: boolean }) {
  return (
    <div>
      <div className="itinerary-header"><div><span className="section-kicker">Your generated plan</span><h2>{itinerary.title}</h2></div><button className="button button-secondary" type="button" onClick={onSave} disabled={saved}>{saved ? 'Saved' : 'Save trip'} <Heart size={16} /></button></div>
      {(itinerary.warnings?.length || 0) > 0 && <div className="alert alert-warning">{(itinerary.warnings || []).join(' ')}</div>}
      {itinerary.costs && <>
        <div className="cost-summary">
          <div><span>Estimated total</span><strong>₹{Number(itinerary.costs.estimated_total).toLocaleString('en-IN')}</strong></div>
          <div><span>Per person</span><strong>₹{Number(itinerary.costs.per_person).toLocaleString('en-IN')}</strong></div>
          <div><span>Daily estimate</span><strong>₹{Number(itinerary.costs.daily).toLocaleString('en-IN')}</strong></div>
          <div><span>Budget status</span><strong className={itinerary.budget_status === 'within_budget' ? 'success-text' : 'warning-text'}>{itinerary.budget_status?.replace('_', ' ')}</strong></div>
        </div>
        <div className="itinerary-cost-breakdown">
          <span>Activities <b>₹{Number(itinerary.costs.activity_cost || 0).toLocaleString('en-IN')}</b></span>
          <span>Accommodation <b>₹{Number(itinerary.costs.accommodation_cost || 0).toLocaleString('en-IN')}</b></span>
          <span>Food <b>₹{Number(itinerary.costs.meal_cost || 0).toLocaleString('en-IN')}</b></span>
          <span>Transport <b>₹{Number(itinerary.costs.transportation_cost || 0).toLocaleString('en-IN')}</b></span>
        </div>
      </>}
      <div className="day-list">{itinerary.days.map(day => <article className="day-card" key={day.day}><div className="day-number">Day {day.day}<span>{day.date}</span></div><div className="day-schedule"><ScheduleBlock title="Morning" block={day.morning} /><ScheduleBlock title="Afternoon" block={day.afternoon} /><ScheduleBlock title="Evening" block={day.evening} /></div></article>)}</div>
    </div>
  )
}

function ScheduleBlock({ title, block }: { title: string; block: any }) {
  if (!block) return null
  const content = typeof block === 'string' ? block : block.activity
  return <div className="schedule-block"><span>{title}</span><h4>{content}</h4>{typeof block !== 'string' && <p>{block.duration} · ₹{Number(block.estimated_cost || 0).toLocaleString('en-IN')}</p>}</div>
}

function BudgetPage() {
  const [destination, setDestination] = useState('')
  const [budget, setBudget] = useState(30000)
  const [duration, setDuration] = useState(4)
  const [travelers, setTravelers] = useState(2)
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event: FormEvent) => {
    event.preventDefault(); setLoading(true); setError('')
    try { setResult(await apiRequest('/api/budget/estimate', { method: 'POST', body: JSON.stringify({ destination, budget, duration, travelers }) })) }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to estimate budget') }
    finally { setLoading(false) }
  }

  return (
    <main className="app-page">
      <div className="page-heading"><div><span className="section-kicker">Trip budget</span><h1>Plan every rupee</h1><p>Estimate transportation, accommodation, food and activities.</p></div></div>
      <div className="budget-layout">
        <form className="panel-form" onSubmit={submit}><h2>Budget details</h2><label>Destination<input required value={destination} onChange={event => setDestination(event.target.value)} placeholder="Hampi" /></label><label>Your budget (₹)<input required type="number" min="1" value={budget} onChange={event => setBudget(Number(event.target.value))} /></label><div className="field-grid"><label>Duration (days)<input required type="number" min="1" max="30" value={duration} onChange={event => setDuration(Number(event.target.value))} /></label><label>Travellers<input required type="number" min="1" max="20" value={travelers} onChange={event => setTravelers(Number(event.target.value))} /></label></div><button className="button button-primary button-full" disabled={loading} type="submit">{loading ? 'Calculating...' : 'Estimate budget'} <BadgeIndianRupee size={18} /></button>{error && <div className="alert alert-error">{error}</div>}</form>
        <section className="budget-result">{result ? <><div className="budget-total"><span>Estimated trip cost</span><strong>₹{Number(result.total).toLocaleString('en-IN')}</strong><p>₹{Number(result.per_person).toLocaleString('en-IN')} per person · ₹{Number(result.daily).toLocaleString('en-IN')} per day</p><span className={result.budget_status === 'within_budget' ? 'status-pill success' : 'status-pill warning'}>{result.budget_status?.replace('_', ' ')}</span></div><div className="breakdown-list">{Object.entries(result.breakdown || {}).map(([label, value]) => <div key={label}><span>{label}</span><strong>₹{Number(value).toLocaleString('en-IN')}</strong></div>)}</div></> : <EmptyState icon={<BadgeIndianRupee />} title="Your estimate will appear here" text="Enter a destination and travel details to calculate the breakdown." action="Choose destination" to="/destinations" />}</section>
      </div>
    </main>
  )
}

function SavedTripsPage() {
  const [trips, setTrips] = useState<SavedTrip[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try { setTrips(await apiRequest('/api/trips')) }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to load trips') }
    finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const remove = async (id: number) => {
    try { await apiRequest(`/api/trips/${id}`, { method: 'DELETE' }); load() }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to delete trip') }
  }

  const complete = async (id: number) => {
    try { await apiRequest(`/api/trips/${id}/complete`, { method: 'POST' }); setTrips(current => current.filter(trip => trip.id !== id)); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to complete trip') }
  }

  return (
    <main className="app-page">
      <div className="page-heading"><div><span className="section-kicker">Your journeys</span><h1>Saved trips</h1></div><NavLink className="button button-primary" to="/itinerary">Plan another <ArrowRight size={17} /></NavLink></div>
      {error && <div className="alert alert-error">{error}</div>}
      {loading ? <PageLoading /> : trips.length ? <div className="saved-grid">{trips.map(trip => <article className="saved-card" key={trip.id}><div className="saved-icon"><MapPin /></div><div><span>{trip.trip_date || 'Flexible dates'}</span><h3>{trip.title}</h3><p>{trip.destination}</p></div><div className="saved-actions">{trip.itinerary_id && <NavLink className="icon-button" to={`/itineraries/${trip.itinerary_id}`} aria-label="View itinerary"><CalendarDays size={17} /></NavLink>}<button className="icon-button" type="button" onClick={() => complete(trip.id)} title="Mark completed"><Luggage size={17} /></button><button className="icon-button danger" type="button" onClick={() => remove(trip.id)} title="Delete trip"><Trash2 size={17} /></button></div></article>)}</div> : <EmptyState icon={<Luggage />} title="No saved trips" text="Generate an itinerary or save a destination to start your travel list." action="Explore destinations" to="/destinations" />}
    </main>
  )
}

function ItineraryDetail() {
  const { id } = useParams()
  const [itinerary, setItinerary] = useState<Itinerary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    apiRequest(`/api/itinerary/${id}`).then(setItinerary).catch(err => setError(err.message)).finally(() => setLoading(false))
  }, [id])

  if (loading) return <PageLoading />
  if (error) return <main className="app-page"><div className="alert alert-error">{error}</div></main>
  if (!itinerary) return null
  return <main className="app-page"><ItineraryDisplay itinerary={itinerary} onSave={() => undefined} saved={true} /></main>
}

function ProfilePage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [interactions, setInteractions] = useState<any[]>([])
  const [evaluation, setEvaluation] = useState<any>(null)
  const [profileLoading, setProfileLoading] = useState(true)
  const [profileError, setProfileError] = useState('')

  useEffect(() => {
    Promise.all([
      apiRequest('/api/interactions').catch(() => []),
      apiRequest('/api/ml/evaluation/me?k=5').catch(() => null),
    ])
      .then(([interactionData, evaluationData]) => {
        setInteractions(interactionData)
        setEvaluation(evaluationData)
      })
      .catch((err) => setProfileError(err instanceof Error ? err.message : 'Unable to load profile activity'))
      .finally(() => setProfileLoading(false))
  }, [])

  const handleLogout = () => { logout(); navigate('/login') }

  return (
    <main className="app-page">
      <div className="profile-layout">
        <aside className="profile-card"><div className="avatar"><UserRound /></div><h1>{user?.name}</h1><p>{user?.email}</p><button className="button button-secondary button-full" type="button" onClick={handleLogout}><LogOut size={17} /> Log out</button></aside>
        <section className="profile-content"><span className="section-kicker">Account overview</span><h2>Your SmartTrip activity</h2>
          {profileLoading ? <PageLoading /> : <>
            {profileError && <div className="alert alert-error">{profileError}</div>}
            <div className="stat-grid">
              <article><Compass /><span>Interactions</span><strong>{interactions.length}</strong></article>
              <article><Sparkles /><span>ML evaluation</span><strong>{evaluation?.users_evaluated || 0}</strong></article>
            </div>
            {evaluation?.data_status && <div className="alert">{evaluation.data_status}</div>}
          </>}
          <NavLink className="button button-primary" to="/saved-trips">View saved trips <ArrowRight size={17} /></NavLink>
        </section>
      </div>
    </main>
  )
}

function NotFound() {
  return <main className="app-page"><EmptyState icon={<Compass />} title="Page not found" text="This destination is outside our current map." action="Return home" to="/" /></main>
}

export default function App() {
  return (
    <>
      <Navbar />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
        <Route path="/destinations" element={<DestinationsPage />} />
        <Route path="/destinations/:id" element={<DestinationDetail />} />
        <Route path="/recommendations" element={<ProtectedRoute><RecommendationsPage /></ProtectedRoute>} />
        <Route path="/itinerary" element={<ProtectedRoute><ItineraryPage /></ProtectedRoute>} />
        <Route path="/itineraries/:id" element={<ProtectedRoute><ItineraryDetail /></ProtectedRoute>} />
        <Route path="/budget" element={<ProtectedRoute><BudgetPage /></ProtectedRoute>} />
        <Route path="/saved-trips" element={<ProtectedRoute><SavedTripsPage /></ProtectedRoute>} />
        <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  )
}
