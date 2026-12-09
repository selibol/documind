import {
  ArrowRightOutlined,
  FilePdfOutlined,
  MessageOutlined,
  ReadOutlined,
} from '@ant-design/icons'
import { Button, Card, Col, Progress, Row, Space, Statistic, Tag, Typography } from 'antd'
import { useNavigate } from 'react-router'

const { Title, Text } = Typography

const demoDocuments = [
  { name: 'Product strategy 2025.pdf', detail: '24 sayfa · Bugün eklendi', color: 'purple' },
  { name: 'Araştırma notları.pdf', detail: '18 sayfa · Dün eklendi', color: 'blue' },
  { name: 'Kullanıcı kılavuzu.pdf', detail: '42 sayfa · 12 Haz', color: 'green' },
]

export default function DashboardPage() {
  const navigate = useNavigate()

  return (
    <div className="page-stack">
      <div className="page-heading heading-with-action">
        <div>
          <Text className="eyebrow">GENEL BAKIŞ</Text>
          <Title level={2}>Kontrol paneli</Title>
          <Text className="muted-copy">Belgelerinizi ve çalışma alanınızı tek yerden takip edin.</Text>
        </div>
        <Button type="primary" icon={<FilePdfOutlined />} onClick={() => navigate('/documents')}>
          Belge ekle
        </Button>
      </div>

      <div className="demo-notice">
        <span className="notice-dot" /> Gösterilen istatistikler ve belgeler demo amaçlıdır.
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} xl={8}>
          <Card className="stat-card" bordered={false}>
            <Statistic title="Toplam belge" value={12} prefix={<FilePdfOutlined />} />
            <Text className="stat-footnote">Çalışma alanınızdaki PDF’ler</Text>
          </Card>
        </Col>
        <Col xs={24} sm={12} xl={8}>
          <Card className="stat-card" bordered={false}>
            <Statistic title="İşlenen sayfa" value={846} prefix={<ReadOutlined />} />
            <Text className="stat-footnote">Demo veri · Son 30 gün</Text>
          </Card>
        </Col>
        <Col xs={24} sm={12} xl={8}>
          <Card className="stat-card" bordered={false}>
            <Statistic title="Soru ve yanıt" value={38} prefix={<MessageOutlined />} />
            <Text className="stat-footnote">Demo veri · Son 30 gün</Text>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} xl={15}>
          <Card
            className="content-card"
            bordered={false}
            title="Son belgeler"
            extra={<Button type="link" onClick={() => navigate('/documents')}>Tümünü gör <ArrowRightOutlined /></Button>}
          >
            <div className="document-list">
              {demoDocuments.map((document) => (
                <div className="document-row" key={document.name}>
                  <div className="document-icon"><FilePdfOutlined /></div>
                  <div className="document-info">
                    <Text strong>{document.name}</Text>
                    <Text className="muted-copy">{document.detail}</Text>
                  </div>
                  <Tag color={document.color}>Demo</Tag>
                </div>
              ))}
            </div>
          </Card>
        </Col>
        <Col xs={24} xl={9}>
          <Card className="content-card usage-card" bordered={false} title="Çalışma alanı">
            <Space direction="vertical" size={10} className="usage-content">
              <Text className="muted-copy">Demo kullanım görünümü</Text>
              <div className="usage-total"><Text strong>12</Text><Text className="muted-copy">/ 50 belge</Text></div>
              <Progress percent={24} showInfo={false} strokeColor="#6558d3" trailColor="#eeedf7" />
              <Text className="small-note">Bu değerler gerçek kullanım kotasını göstermez.</Text>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  )
}
