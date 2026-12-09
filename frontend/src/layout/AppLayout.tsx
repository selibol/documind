import {
  AppstoreOutlined,
  FilePdfOutlined,
  MessageOutlined,
  PlusOutlined,
  SearchOutlined,
} from '@ant-design/icons'
import { Avatar, Button, Input, Layout, Menu, Typography } from 'antd'
import type { MenuProps } from 'antd'
import { useLocation, useNavigate, Outlet } from 'react-router'

const { Header, Sider, Content } = Layout
const { Text } = Typography

const menuItems: MenuProps['items'] = [
  { key: '/', icon: <AppstoreOutlined />, label: 'Kontrol Paneli' },
  { key: '/documents', icon: <FilePdfOutlined />, label: 'Belgeler' },
  { key: '/chat', icon: <MessageOutlined />, label: 'Sohbet' },
]

export default function AppLayout() {
  const location = useLocation()
  const navigate = useNavigate()
  const selectedKey = location.pathname === '/' ? '/' : `/${location.pathname.split('/')[1]}`

  return (
    <Layout className="app-shell">
      <Sider
        className="app-sider"
        theme="light"
        width={248}
        breakpoint="lg"
        collapsedWidth={0}
      >
        <div className="brand-lockup">
          <div className="brand-mark">D</div>
          <div>
            <Text strong className="brand-name">DocuMind</Text>
            <Text className="brand-caption">PDF bilgi alanınız</Text>
          </div>
        </div>

        <div className="workspace-label">ÇALIŞMA ALANI</div>
        <Menu
          className="primary-menu"
          mode="inline"
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />

        <div className="sidebar-bottom">
          <div className="sidebar-tip">
            <div className="tip-icon"><FilePdfOutlined /></div>
            <Text strong>Bilgilerinizi bir araya getirin</Text>
            <Text className="muted-copy">PDF belgelerinizi ekleyerek çalışma alanınızı oluşturun.</Text>
            <Button block type="primary" icon={<PlusOutlined />} onClick={() => navigate('/documents')}>
              Belge ekle
            </Button>
          </div>
          <div className="profile-row">
            <Avatar style={{ backgroundColor: '#e9e7ff', color: '#5549c4' }}>D</Avatar>
            <div className="profile-copy">
              <Text strong>Demo kullanıcı</Text>
              <Text className="muted-copy">Kişisel çalışma alanı</Text>
            </div>
          </div>
        </div>
      </Sider>

      <Layout className="main-layout">
        <Header className="top-header">
          <div className="header-search">
            <Input
              aria-label="Ara"
              prefix={<SearchOutlined className="search-icon" />}
              placeholder="Belgelerinizde arayın"
              variant="borderless"
            />
          </div>
          <div className="header-actions">
            <span className="demo-pill"><span /> DEMO ORTAMI</span>
            <Avatar size={34} style={{ backgroundColor: '#e9e7ff', color: '#5549c4' }}>D</Avatar>
          </div>
        </Header>
        <Content className="page-content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  )
}
