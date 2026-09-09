import { Component, type ReactNode } from 'react';

export default class AppErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (this.state.failed) return (
      <main role="alert" className="p-8 text-center space-y-4">
        <p>This page could not be loaded.</p>
        <button className="px-4 py-2 border rounded" onClick={() => window.location.reload()}>Reload page</button>
        <a className="block underline" href="/">Go home</a>
      </main>
    );
    return this.props.children;
  }
}
