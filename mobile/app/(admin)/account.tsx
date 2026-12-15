import React from 'react';
import { Button, Card, H1, P, Screen } from '../../src/components/ui';
import { useAuth } from '../../src/lib/auth';

export default function AdminAccount() {
  const { user, signOut } = useAuth();
  return (
    <Screen>
      <H1>{user?.name}</H1>
      <Card><P>{user?.email}</P><P muted>Administrator</P></Card>
      <Button title="Log out" kind="secondary" onPress={signOut} />
    </Screen>
  );
}
