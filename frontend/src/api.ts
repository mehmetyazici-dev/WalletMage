const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export type User = {
  id: number;
  email: string;
  created_at: string;
};

export type Expense = {
  id: number;
  user_id: number;
  amount: string;
  currency: string;
  category: string;
  description: string | null;
  spent_at: string;
  created_at: string;
};

export type ExpenseCreate = {
  amount: string;
  currency: string;
  category: string;
  description: string | null;
  spent_at: string;
};

export type CategoryTotal = {
  category: string;
  total_amount: string;
  expense_count: number;
};

export type MonthlySummary = {
  year: number;
  month: number;
  total_amount: string;
  expense_count: number;
  categories: CategoryTotal[];
};

export type AssistantResponse = {
  answer: string;
  used_tools: string[];
};

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}.`;
    const body = await response.json().catch(() => null);
    if (body?.detail) {
      message = body.detail;
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export function register(email: string, password: string): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function login(email: string, password: string): Promise<{ access_token: string; token_type: string }> {
  return request("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getCurrentUser(token: string): Promise<User> {
  return request<User>("/users/me", {}, token);
}

export function listExpenses(token: string): Promise<Expense[]> {
  return request<Expense[]>("/expenses", {}, token);
}

export function createExpense(token: string, expense: ExpenseCreate): Promise<Expense> {
  return request<Expense>("/expenses", {
    method: "POST",
    body: JSON.stringify(expense),
  }, token);
}

export function getMonthlySummary(token: string, year: number, month: number): Promise<MonthlySummary> {
  return request<MonthlySummary>(`/analytics/monthly-summary?year=${year}&month=${month}`, {}, token);
}

export function sendAssistantMessage(token: string, message: string): Promise<AssistantResponse> {
  return request<AssistantResponse>("/assistant/chat", {
    method: "POST",
    body: JSON.stringify({ message }),
  }, token);
}
