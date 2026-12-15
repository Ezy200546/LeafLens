import { Redirect } from 'expo-router';
import React from 'react';
import { Loading } from '../src/components/ui';
import { useAuth } from '../src/lib/auth';

/** Entry point: send each person to the right part of the app for their role. */
export default function Index() {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Redirect href="/login" />;
  if (user.role === 'farmer') return <Redirect href="/home" />;
  if (user.role === 'agronomist') return <Redirect href="/cases" />;
  return <Redirect href="/applications" />;
}
