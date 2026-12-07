import { createBrowserRouter } from 'react-router-dom'
import { AppShellLayout } from './components/AppShell'
import { RouteErrorBoundary } from './components/RouteErrorBoundary'
import Chat from './pages/Chat'
import ExploreHome from './pages/ExploreHome'
import ExploreReflect from './pages/ExploreReflect'
import ExploreResult from './pages/ExploreResult'
import ExploreScale from './pages/ExploreScale'
import History from './pages/History'
import Home from './pages/Home'
import NotFound from './pages/NotFound'
import Questionnaire from './pages/Questionnaire'
import Report from './pages/Report'
import Settings from './pages/Settings'
import WikiArticle from './pages/WikiArticle'
import WikiList from './pages/WikiList'

export const routes = [
  {
    path: '/',
    element: <AppShellLayout />,
    errorElement: <RouteErrorBoundary />,
    children: [
      { index: true, element: <Home /> },
      { path: 'assess/:scaleId', element: <Questionnaire /> },
      { path: 'report/:id', element: <Report /> },
      { path: 'history', element: <History /> },
      { path: 'chat', element: <Chat /> },
      { path: 'chat/:sessionId', element: <Chat /> },
      { path: 'wiki', element: <WikiList /> },
      { path: 'wiki/:slug', element: <WikiArticle /> },
      { path: 'explore', element: <ExploreHome /> },
      { path: 'explore/reflect', element: <ExploreReflect /> },
      { path: 'explore/result/:id', element: <ExploreResult /> },
      { path: 'explore/:kind', element: <ExploreScale /> },
      { path: 'settings', element: <Settings /> },
      { path: '*', element: <NotFound /> },
    ],
  },
]

export const router = createBrowserRouter(routes)
