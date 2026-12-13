// Entry point of the SNOC frontend: mounts the root <App /> into the
// #root element inside index.html and enables React StrictMode.
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

// Attach the React root to the #root div and render the app.
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
