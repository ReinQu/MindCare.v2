import { createBrowserRouter } from 'react-router-dom'
import { AppShellLayout } from './components/AppShell'
import { RouteErrorBoundary } from './components/RouteErrorBoundary'
import Chat from './pages/Chat'
import History from './pages/History'
import Home from './pages/Home'
import NotFound from './pages/NotFound'
import PlaceholderPage from './pages/PlaceholderPage'
import Questionnaire from './pages/Questionnaire'
import Report from './pages/Report'
import Settings from './pages/Settings'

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
      {
        path: 'explore',
        element: (
          <PlaceholderPage
            eyebrow="自我探索（安全版）"
            title="依恋、应对方式与引导式反思"
            description="非诊断的自我觉察工具：结合维度自查与结构化自由书写反思。"
            milestone="M11"
            highlights={[
              '12 题依恋焦虑/回避维度自查 + 16 题保护方式自查',
              '引导卡自由书写（危机规则前置，不调模型即返回求助资源）',
              '后端 Pydantic 结构化输出校验 + 内容护栏（不诊断、不贴标签）',
            ]}
          />
        ),
      },
      {
        path: 'explore/:kind',
        element: (
          <PlaceholderPage
            eyebrow="自我探索（安全版）"
            title="探索维度详情"
            description="该子页面将在 M11 接入对应量表与结果视图。"
            milestone="M11"
            highlights={['支持 /explore/attachment 与 /explore/coping']}
          />
        ),
      },
      {
        path: 'settings',
        element: <Settings />,
      },
      { path: '*', element: <NotFound /> },
    ],
  },
]

export const router = createBrowserRouter(routes)
