import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { lazy, Suspense } from 'react';
import AppErrorBoundary from './components/AppErrorBoundary';
import { useAuth } from './contexts/AuthContext';
import MainLayout from './components/layout/MainLayout';
const Feed = lazy(() => import('./pages/Feed'));
const SSBHub = lazy(() => import('./pages/SSBHub'));
const FitnessTracker = lazy(() => import('./pages/mobile/FitnessTracker'));
const LocalityMap = lazy(() => import('./pages/LocalityMap'));
const Profile = lazy(() => import('./pages/Profile'));
const Settings = lazy(() => import('./pages/Settings'));
const ChatPage = lazy(() => import('./pages/ChatPage'));
const AIMentor = lazy(() => import('./pages/mobile/AIMentor'));
const Login = lazy(() => import('./pages/auth/Login'));
const Register = lazy(() => import('./pages/auth/Register'));
const Landing = lazy(() => import('./pages/Landing'));
const Groups = lazy(() => import('./pages/Groups'));
const Events = lazy(() => import('./pages/Events'));
const PPDTPractice = lazy(() => import('./pages/ssb/PPDTPractice'));
const TATPractice = lazy(() => import('./pages/ssb/TATPractice'));
const WATPractice = lazy(() => import('./pages/ssb/WATPractice'));
const SRTPractice = lazy(() => import('./pages/ssb/SRTPractice'));
const Connections = lazy(() => import('./pages/Connections'));

function AppRoutes() {
  const { isAuthenticated } = useAuth();

  return (
    <Routes>
      <Route
        path="/"
        element={isAuthenticated ? <Navigate to="/feed" replace /> : <Landing />}
      />
      <Route
        path="/login"
        element={isAuthenticated ? <Navigate to="/feed" replace /> : <Login />}
      />
      <Route
        path="/register"
        element={isAuthenticated ? <Navigate to="/feed" replace /> : <Register />}
      />

      <Route
        path="/*"
        element={
          isAuthenticated ? (
            <MainLayout>
              <Routes>
                <Route path="/feed" element={<Feed />} />
                <Route path="/ssb" element={<SSBHub />} />
                <Route path="/ssb/ppdt" element={<PPDTPractice />} />
                <Route path="/ssb/tat" element={<TATPractice />} />
                <Route path="/ssb/wat" element={<WATPractice />} />
                <Route path="/ssb/srt" element={<SRTPractice />} />
                <Route path="/fitness" element={<FitnessTracker />} />
                <Route path="/map" element={<LocalityMap />} />
                <Route path="/chat" element={<ChatPage />} />
                <Route path="/profile" element={<Profile />} />
                <Route path="/profile/:username" element={<Profile />} />
                <Route path="/connections" element={<Connections />} />
                <Route path="/settings/*" element={<Settings />} />
                <Route path="/ai-mentor" element={<AIMentor />} />
                <Route path="/groups" element={<Groups />} />
                <Route path="/events" element={<Events />} />
                <Route path="*" element={<main className="p-8">Page not found. <a href="/feed" className="underline">Return to your feed</a></main>} />
              </Routes>
            </MainLayout>
          ) : (
            <Navigate to="/" replace />
          )
        }
      />
    </Routes>
  );
}

function App() {
  return (
    <Router>
      <AppErrorBoundary>
        <Suspense fallback={<div role="status" className="p-8 text-center">Loading page...</div>}>
          <AppRoutes />
        </Suspense>
      </AppErrorBoundary>
    </Router>
  );
}

export default App;
