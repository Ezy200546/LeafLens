import React from 'react';
import { Button, Card, H1, P, Screen } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';

export default function Profile() {
  const { user, signOut } = useAuth();
  return (
    <Screen>
      <H1>{user?.name}</H1>
      <Card>
        <P>{user?.email}</P>
        <P muted>{user?.district}</P>
        <P muted>Status: {user?.status} (verified by an administrator)</P>
      </Card>
      <Button title="Log out" kind="secondary" onPress={signOut} />
    </Screen>
  );
}
