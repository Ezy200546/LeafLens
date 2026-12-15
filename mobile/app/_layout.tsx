import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { AuthProvider } from '../src/lib/auth';
import { colors } from '../src/lib/theme';

export default function RootLayout() {
  return (
    <AuthProvider>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerTintColor: colors.primaryDark, headerStyle: { backgroundColor: colors.bg }, contentStyle: { backgroundColor: colors.bg } }}>
        <Stack.Screen name="index" options={{ headerShown: false }} />
        <Stack.Screen name="(auth)" options={{ headerShown: false }} />
        <Stack.Screen name="(farmer)" options={{ headerShown: false }} />
        <Stack.Screen name="(agronomist)" options={{ headerShown: false }} />
        <Stack.Screen name="(admin)" options={{ headerShown: false }} />
        <Stack.Screen name="plot/new" options={{ title: 'New plot' }} />
        <Stack.Screen name="plot/[id]" options={{ title: 'Plot' }} />
        <Stack.Screen name="report/[id]" options={{ title: 'Diagnosis' }} />
        <Stack.Screen name="admin/[id]" options={{ title: 'Application' }} />
      </Stack>
    </AuthProvider>
  );
}
