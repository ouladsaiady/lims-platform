function Login({
  username,
  setUsername,
  password,
  setPassword,
  error,
  loading,
  handleLogin,
}) {
  return (
    <div className="login-page">
      <div className="login-card">
        <div className="logo">🧬</div>

        <h1>LIMS Platform</h1>

        <p className="subtitle">
          Laboratory Information Management System
        </p>

        <form onSubmit={handleLogin}>
          <label htmlFor="username">Username</label>
          <input
            id="username"
            type="text"
            placeholder="Enter your username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
            required
          />

          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            placeholder="Enter your password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            required
          />

          {error && (
            <p role="alert" style={{ color: '#dc2626' }}>
              {error}
            </p>
          )}

          <button type="submit" disabled={loading}>
            {loading ? 'Signing In...' : 'Sign In'}
          </button>
        </form>

        <p className="footer-text">
          Secure laboratory management
        </p>
      </div>
    </div>
  )
}

export default Login
