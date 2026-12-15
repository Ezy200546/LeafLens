import * as SecureStore from 'expo-secure-store';

const KEY = 'leaflens_token';

export async function loadToken(): Promise<string | null> {
  try { return await SecureStore.getItemAsync(KEY); } catch { return null; }
}
export async function saveToken(token: string): Promise<void> {
  await SecureStore.setItemAsync(KEY, token);
}
export async function clearToken(): Promise<void> {
  try { await SecureStore.deleteItemAsync(KEY); } catch { /* nothing stored */ }
}
