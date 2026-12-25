import type {
    AuthResponse,
    ChatSession,
    ChatSessionDetail,
    CreateSessionResponse,
    LoginCredentials,
    Message,
    PaginatedResponse,
  RegisterData,
    SendMessageResponse,
    User,
  } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

function extractErrorMessage(errorBody: unknown): string {
  if (!errorBody || typeof errorBody !== 'object') return 'Request failed';
  const body = errorBody as Record<string, unknown>;
  if (typeof body.detail === 'string') return body.detail;
  for (const value of Object.values(body)) {
    if (Array.isArray(value) && typeof value[0] === 'string') return value[0];
    if (typeof value === 'string') return value;
  }
  return 'Request failed';
}

class ApiService {
  private accessToken: string | null = null;
  private refreshToken: string | null = null;

  constructor() {
    this.accessToken = localStorage.getItem('access_token');
    this.refreshToken = localStorage.getItem('refresh_token');
  }

  setTokens(access: string, refresh: string) {
    this.accessToken = access;
    this.refreshToken = refresh;
    localStorage.setItem('access_token', access);
    localStorage.setItem('refresh_token', refresh);
  }

  clearTokens() {
    this.accessToken = null;
    this.refreshToken = null;
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

      private async request<T>(endpoint: string, options: RequestInit = {}, retry = true): Promise<T> {
        const headers: Record<string, string> = {
          'Content-Type': 'application/json',
          ...(options.headers as Record<string, string> | undefined),
        };

        if (this.accessToken) {
          headers.Authorization = `Bearer ${this.accessToken}`;
        }

        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
          ...options,
          headers,
        });

          if (response.status === 401 && this.refreshToken && retry) {
            const refreshed = await this.refreshAccessToken();
            if (refreshed) {
              return this.request<T>(endpoint, options, false);
            }
            this.clearTokens();
            throw new Error('Session expired. Please sign in again.');
          }

          if (!response.ok) {
            const errorBody = await response.json().catch(() => null);
            throw new Error(extractErrorMessage(errorBody));
          }

          if (response.status === 204) {
            return {} as T;
          }

          return response.json();
        }

  private async refreshAccessToken(): Promise<boolean> {
        if (!this.refreshToken) return false;
        try {
          const response = await fetch(`${API_BASE_URL}/auth/refresh/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh: this.refreshToken }),
          });

          if (response.ok) {
            const data = await response.json();
            this.setTokens(data.access, data.refresh || this.refreshToken);
            return true;
          }
        } catch {
          // Ignore refresh network error
        }
        return false;
      }

  // Auth endpoints
          async login(credentials: LoginCredentials): Promise<AuthResponse> {
            const data = await this.request<AuthResponse>('/auth/login/', {
              method: 'POST',
              body: JSON.stringify(credentials),
          }, false);
        this.setTokens(data.access, data.refresh);
        return data;
      }

          async register(payload: RegisterData): Promise<AuthResponse> {
            const data = await this.request<AuthResponse>('/auth/register/', {
              method: 'POST',
            body: JSON.stringify(payload),
    }, false);
        this.setTokens(data.access, data.refresh);
        return data;
      }

  async getCurrentUser(): Promise<User> {
        return this.request<User>('/auth/me/');
      }

  async logout(): Promise<void> {
        if (this.refreshToken && this.accessToken) {
          try {
            await this.request('/auth/logout/', {
              method: 'POST',
              body: JSON.stringify({ refresh: this.refreshToken }),
            }, false);
          } catch {
            // Proceed with clearing local tokens even if server call fails
          }
        }
        this.clearTokens();
      }

  async deleteAccount(password: string): Promise<void> {
        await this.request('/auth/me/', {
          method: 'DELETE',
          body: JSON.stringify({ password }),
        }, false);
        this.clearTokens();
      }

  // User chat endpoints
  async getUserSessions(): Promise<PaginatedResponse<ChatSession>> {
        return this.request<PaginatedResponse<ChatSession>>('/chat/sessions/');
      }

          async createSession(title?: string): Promise<ChatSessionDetail> {
            const data = await this.request<CreateSessionResponse>('/chat/sessions/', {
              method: 'POST',
              body: JSON.stringify(title ? { title } : {}),
            });
            return data.session ?? data;
          }

  async getSession(sessionId: string): Promise < ChatSessionDetail > {
              return this.request<ChatSessionDetail>(`/chat/sessions/${sessionId}/`);
            }

  async sendMessage(sessionId: string, content: string): Promise < SendMessageResponse > {
              return this.request<SendMessageResponse>(`/chat/sessions/${sessionId}/messages/`, {
                method: 'POST',
                body: JSON.stringify({ content }),
              });
            }

                async requestHandoff(sessionId: string, reason?: string): Promise<{ session: ChatSession; message: Message }> {
                  return this.request<{ session: ChatSession; message: Message }>(`/chat/sessions/${sessionId}/handoff/`, {
                    method: 'POST',
                    body: JSON.stringify(reason ? { reason } : {}),
                  });
                }

  // Admin chat endpoints
  async getAllSessions(params?: { status?: string; search?: string }): Promise<PaginatedResponse<ChatSession>> {
                  const searchParams = new URLSearchParams();
                  if (params?.status) searchParams.append('status', params.status);
                  if (params?.search) searchParams.append('search', params.search);
                  const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
                  return this.request<PaginatedResponse<ChatSession>>(`/admin/chat/sessions/${query}`);
                }

  async getAdminSession(sessionId: string): Promise < ChatSessionDetail > {
                    return this.request<ChatSessionDetail>(`/admin/chat/sessions/${sessionId}/`);
                  }

  async assignAgent(sessionId: string): Promise < ChatSession > {
                    return this.request<ChatSession>(`/admin/chat/sessions/${sessionId}/assign/`, {
                      method: 'POST',
                      body: JSON.stringify({}),
                    });
                  }

  async resolveSession(sessionId: string): Promise < ChatSession > {
                    return this.request<ChatSession>(`/admin/chat/sessions/${sessionId}/resolve/`, {
                      method: 'POST',
                      body: JSON.stringify({}),
                    });
                  }

  async searchSessions(query: string): Promise < PaginatedResponse < ChatSession >> {
                    return this.request<PaginatedResponse<ChatSession>>(
                      `/admin/chat/sessions/search/?q=${encodeURIComponent(query)}`
                    );
                  }
                }

export const api = new ApiService();
