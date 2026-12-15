import { Redirect, Stack } from 'expo-router';
import React from 'react';
import { useAuth } from '../../src/lib/auth';

export default function AuthLayout() {
  const { user, loading } = useAuth();
  if (!loading && user) return <Redirect href="/" />;
  return <Stack screenOptions={{ headerShown: false }} />;
}
