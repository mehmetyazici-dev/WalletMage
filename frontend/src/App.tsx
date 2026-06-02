import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  AssistantResponse,
  Expense,
  ExpenseCreate,
  MonthlySummary,
  createExpense,
  getCurrentUser,
  getMonthlySummary,
  listExpenses,
  login,
  register,
  sendAssistantMessage,
  User,
} from "./api";
import { clearStoredToken, getStoredToken, storeToken } from "./auth";

type Page = "login" | "register" | "dashboard" | "assistant";

type Session = {
  token: string;
  user: User | null;
};

function currentYearMonth(): { year: number; month: number } {
  const now = new Date();
  return { year: now.getFullYear(), month: now.getMonth() + 1 };
}

function todayForInput(): string {
  return new Date().toISOString().slice(0, 10);
}

export default function App() {
  const [page, setPage] = useState<Page>("login");
  const [session, setSession] = useState<Session>(() => ({
    token: getStoredToken() ?? "",
    user: null,
  }));
  const [bootError, setBootError] = useState("");

  useEffect(() => {
    if (!session.token) {
      return;
    }

    getCurrentUser(session.token)
      .then((user) => {
        setSession((current) => ({ ...current, user }));
        setPage("dashboard");
      })
      .catch(() => {
        clearStoredToken();
        setSession({ token: "", user: null });
        setBootError("Your saved login expired. Please log in again.");
      });
  }, []);

  function handleAuthenticated(token: string, user: User | null = null) {
    storeToken(token);
    setSession({ token, user });
    setPage("dashboard");
  }

  function handleLogout() {
    clearStoredToken();
    setSession({ token: "", user: null });
    setPage("login");
  }

  if (!session.token) {
    return (
      <main className="auth-shell">
        <section className="auth-panel">
          <div>
            <p className="eyebrow">WalletMage</p>
            <h1>{page === "register" ? "Create your account" : "Sign in"}</h1>
            <p className="muted">Track expenses, review monthly totals, and ask simple finance questions.</p>
          </div>

          {bootError && <p className="notice">{bootError}</p>}

          {page === "register" ? (
            <RegisterPage onNavigate={setPage} onRegistered={() => setPage("login")} />
          ) : (
            <LoginPage onNavigate={setPage} onAuthenticated={handleAuthenticated} />
          )}
        </section>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div>
          <p className="eyebrow">WalletMage</p>
          <h1>Finance workspace</h1>
          <p className="muted">{session.user?.email ?? "Signed in"}</p>
        </div>
        <nav>
          <button className={page === "dashboard" ? "active" : ""} onClick={() => setPage("dashboard")}>
            Dashboard
          </button>
          <button className={page === "assistant" ? "active" : ""} onClick={() => setPage("assistant")}>
            AI Assistant
          </button>
        </nav>
        <button className="secondary" onClick={handleLogout}>
          Log out
        </button>
      </aside>

      <section className="content">
        {page === "assistant" ? (
          <AssistantPage token={session.token} />
        ) : (
          <DashboardPage token={session.token} />
        )}
      </section>
    </main>
  );
}

function LoginPage({
  onNavigate,
  onAuthenticated,
}: {
  onNavigate: (page: Page) => void;
  onAuthenticated: (token: string, user: User | null) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const tokenResponse = await login(email, password);
      const user = await getCurrentUser(tokenResponse.access_token);
      onAuthenticated(tokenResponse.access_token, user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not log in.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="form-stack">
      <label>
        Email
        <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required />
      </label>
      <label>
        Password
        <input value={password} onChange={(event) => setPassword(event.target.value)} type="password" required />
      </label>
      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Signing in..." : "Sign in"}
      </button>
      <button type="button" className="link-button" onClick={() => onNavigate("register")}>
        Create an account
      </button>
    </form>
  );
}

function RegisterPage({
  onNavigate,
  onRegistered,
}: {
  onNavigate: (page: Page) => void;
  onRegistered: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    setIsSubmitting(true);

    try {
      await register(email, password);
      setMessage("Account created. You can sign in now.");
      onRegistered();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="form-stack">
      <label>
        Email
        <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required />
      </label>
      <label>
        Password
        <input
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          type="password"
          minLength={8}
          required
        />
      </label>
      {error && <p className="error">{error}</p>}
      {message && <p className="notice">{message}</p>}
      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Creating..." : "Create account"}
      </button>
      <button type="button" className="link-button" onClick={() => onNavigate("login")}>
        Back to login
      </button>
    </form>
  );
}

function DashboardPage({ token }: { token: string }) {
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [summary, setSummary] = useState<MonthlySummary | null>(null);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const { year, month } = useMemo(currentYearMonth, []);

  async function loadDashboard() {
    setError("");
    setIsLoading(true);
    try {
      const [expenseRows, monthlySummary] = await Promise.all([
        listExpenses(token),
        getMonthlySummary(token, year, month),
      ]);
      setExpenses(expenseRows);
      setSummary(monthlySummary);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load dashboard.");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, [token]);

  return (
    <div className="page-grid">
      <section className="panel hero-panel">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h2>Your current month</h2>
        </div>
        {summary && <MonthlySummaryCard summary={summary} />}
      </section>

      <section className="panel">
        <h2>Add expense</h2>
        <AddExpenseForm token={token} onCreated={loadDashboard} />
      </section>

      <section className="panel wide">
        <div className="section-header">
          <h2>Expenses</h2>
          {isLoading && <span className="muted">Loading...</span>}
        </div>
        {error && <p className="error">{error}</p>}
        <ExpenseList expenses={expenses} />
      </section>
    </div>
  );
}

function MonthlySummaryCard({ summary }: { summary: MonthlySummary }) {
  return (
    <div className="summary-card">
      <div>
        <span className="muted">Total spent</span>
        <strong>{money(summary.total_amount)}</strong>
      </div>
      <div>
        <span className="muted">Expenses</span>
        <strong>{summary.expense_count}</strong>
      </div>
      <div>
        <span className="muted">Month</span>
        <strong>
          {summary.month}/{summary.year}
        </strong>
      </div>
      <ul>
        {summary.categories.map((category) => (
          <li key={category.category}>
            <span>{category.category}</span>
            <span>{money(category.total_amount)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function AddExpenseForm({ token, onCreated }: { token: string; onCreated: () => Promise<void> }) {
  const [form, setForm] = useState({
    amount: "",
    currency: "USD",
    category: "",
    description: "",
    spent_at: todayForInput(),
  });
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    const payload: ExpenseCreate = {
      amount: form.amount,
      currency: form.currency,
      category: form.category,
      description: form.description.trim() ? form.description : null,
      spent_at: new Date(`${form.spent_at}T12:00:00`).toISOString(),
    };

    try {
      await createExpense(token, payload);
      setForm({ amount: "", currency: "USD", category: "", description: "", spent_at: todayForInput() });
      await onCreated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create expense.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="form-stack compact">
      <label>
        Amount
        <input
          value={form.amount}
          onChange={(event) => setForm({ ...form, amount: event.target.value })}
          type="number"
          min="0.01"
          step="0.01"
          required
        />
      </label>
      <label>
        Currency
        <input
          value={form.currency}
          onChange={(event) => setForm({ ...form, currency: event.target.value.toUpperCase() })}
          maxLength={3}
          required
        />
      </label>
      <label>
        Category
        <input
          value={form.category}
          onChange={(event) => setForm({ ...form, category: event.target.value })}
          required
        />
      </label>
      <label>
        Description
        <input
          value={form.description}
          onChange={(event) => setForm({ ...form, description: event.target.value })}
        />
      </label>
      <label>
        Date
        <input
          value={form.spent_at}
          onChange={(event) => setForm({ ...form, spent_at: event.target.value })}
          type="date"
          required
        />
      </label>
      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving..." : "Add expense"}
      </button>
    </form>
  );
}

function ExpenseList({ expenses }: { expenses: Expense[] }) {
  if (expenses.length === 0) {
    return <p className="muted">No expenses yet.</p>;
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Category</th>
            <th>Description</th>
            <th>Amount</th>
          </tr>
        </thead>
        <tbody>
          {expenses.map((expense) => (
            <tr key={expense.id}>
              <td>{new Date(expense.spent_at).toLocaleDateString()}</td>
              <td>{expense.category}</td>
              <td>{expense.description ?? ""}</td>
              <td>
                {money(expense.amount)} {expense.currency}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AssistantPage({ token }: { token: string }) {
  const [message, setMessage] = useState("Give me my monthly spending summary.");
  const [responses, setResponses] = useState<AssistantResponse[]>([]);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const response = await sendAssistantMessage(token, message);
      setResponses((current) => [response, ...current]);
      setMessage("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not ask assistant.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="assistant-layout">
      <section className="panel">
        <p className="eyebrow">AI assistant</p>
        <h2>Ask about expenses</h2>
        <form onSubmit={handleSubmit} className="form-stack">
          <label>
            Message
            <textarea value={message} onChange={(event) => setMessage(event.target.value)} rows={5} required />
          </label>
          {error && <p className="error">{error}</p>}
          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Asking..." : "Ask assistant"}
          </button>
        </form>
      </section>

      <section className="panel">
        <h2>Answers</h2>
        <div className="answer-stack">
          {responses.length === 0 && <p className="muted">No assistant answers yet.</p>}
          {responses.map((response, index) => (
            <article className="answer" key={`${response.answer}-${index}`}>
              <p>{response.answer}</p>
              <span>Used: {response.used_tools.join(", ")}</span>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

function money(value: string): string {
  return Number(value).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}
