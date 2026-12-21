import React, { createContext, useContext, useEffect, useState } from 'react';
import {
  onAuthStateChanged,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  updateProfile,
  sendPasswordResetEmail,
  signOut as firebaseSignOut,
} from 'firebase/auth';
import { auth, isFirebaseConfigured } from '../config/firebase';

const AuthContext = createContext(null);

function friendlyAuthError(err) {
  const code = err?.code || '';
  switch (code) {
    case 'auth/invalid-credential':
    case 'auth/wrong-password':
    case 'auth/user-not-found':
      return 'Invalid email or password.';
    case 'auth/email-already-in-use':
      return 'An account with this email already exists.';
    case 'auth/weak-password':
      return 'Password must be at least 6 characters.';
    case 'auth/invalid-email':
      return 'Please enter a valid email address.';
    case 'auth/too-many-requests':
      return 'Too many attempts. Please try again later.';
    default:
      return err?.message || 'Authentication failed. Please try again.';
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isFirebaseConfigured || !auth) {
      setLoading(false);
      return;
    }
    const unsubscribe = onAuthStateChanged(auth, (firebaseUser) => {
      setUser(firebaseUser);
      setLoading(false);
    });
    return () => unsubscribe();
  }, []);

  const ensureConfigured = () => {
    if (!isFirebaseConfigured || !auth) {
      throw new Error(
        'Firebase is not configured yet. Add VITE_FIREBASE_* keys to frontend/.env.'
      );
    }
  };

  const login = async (email, password) => {
    setError(null);
    try {
      ensureConfigured();
      const cred = await signInWithEmailAndPassword(auth, email.trim(), password);
      return cred.user;
    } catch (err) {
      const msg = friendlyAuthError(err);
      setError(msg);
      throw new Error(msg);
    }
  };

  const register = async (fullName, email, password) => {
    setError(null);
    try {
      ensureConfigured();
      const cred = await createUserWithEmailAndPassword(auth, email.trim(), password);
      if (fullName && fullName.trim()) {
        await updateProfile(cred.user, { displayName: fullName.trim() });
        await cred.user.reload();
        await cred.user.getIdToken(true);
        setUser(auth.currentUser ? { ...auth.currentUser } : cred.user);
      }
      return cred.user;
    } catch (err) {
      const msg = friendlyAuthError(err);
      setError(msg);
      throw new Error(msg);
    }
  };

  const resetPassword = async (email) => {
    setError(null);
    try {
      ensureConfigured();
      await sendPasswordResetEmail(auth, email.trim());
    } catch (err) {
      const msg = friendlyAuthError(err);
      setError(msg);
      throw new Error(msg);
    }
  };

  const logout = async () => {
    setError(null);
    if (isFirebaseConfigured && auth) {
      await firebaseSignOut(auth);
    }
    setUser(null);
  };

  const getIdToken = async () => {
    if (!auth?.currentUser) return null;
    return await auth.currentUser.getIdToken();
  };

  const value = {
    user,
    loading,
    error,
    setError,
    isAuthenticated: Boolean(user),
    isFirebaseConfigured,
    login,
    register,
    resetPassword,
    logout,
    getIdToken,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider.');
  }
  return ctx;
}
