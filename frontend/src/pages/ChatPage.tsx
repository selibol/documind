import { RobotOutlined, SendOutlined, UserOutlined } from '@ant-design/icons'
import { Alert, Avatar, Button, Card, Input, Typography } from 'antd'
import { FormEvent, useState } from 'react'

const { Title, Text } = Typography

type ChatMessage = {
  role: 'assistant' | 'user'
  text: string
}

const starterMessages: ChatMessage[] = [
  { role: 'assistant', text: 'Merhaba! Belgeleriniz hakkında sorularınızı burada sorabilirsiniz.' },
  { role: 'user', text: 'Henüz hangi belgeler eklendi?' },
  { role: 'assistant', text: 'Bu sohbet ekranı demo modunda. Gerçek belge arama ve yapay zekâ yanıtları henüz bağlı değil.' },
]

export default function ChatPage() {
  const [messages, setMessages] = useState(starterMessages)
  const [draft, setDraft] = useState('')

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const question = draft.trim()
    if (!question) return

    setMessages((current) => [
      ...current,
      { role: 'user', text: question },
      { role: 'assistant', text: 'Demo modu: Bu mesaj backend’e gönderilmedi ve gerçek bir yanıt üretilmedi.' },
    ])
    setDraft('')
  }

  return (
    <div className="page-stack chat-page">
      <div className="page-heading">
        <Text className="eyebrow">BELGELERİNİZE SORUN</Text>
        <Title level={2}>Sohbet</Title>
        <Text className="muted-copy">Yüklediğiniz kaynaklar hakkında yanıtlar alın.</Text>
      </div>

      <Alert
        className="demo-alert"
        type="info"
        showIcon
        message="Sohbet ekranı demo modundadır."
        description="Mesajlar yalnızca bu sayfada yerel olarak gösterilir; RAG veya LLM bağlantısı yoktur."
      />

      <Card className="content-card chat-card" bordered={false}>
        <div className="chat-context">
          <div>
            <Text strong>Yeni sohbet</Text>
            <Text className="muted-copy">Kaynak seçilmedi</Text>
          </div>
          <span className="source-count">0 kaynak</span>
        </div>
        <div className="chat-messages" aria-live="polite">
          {messages.map((message, index) => (
            <div className={`chat-message ${message.role}`} key={`${message.role}-${index}`}>
              <Avatar
                size={32}
                icon={message.role === 'assistant' ? <RobotOutlined /> : <UserOutlined />}
                className={message.role === 'assistant' ? 'assistant-avatar' : 'user-avatar'}
              />
              <div className="message-body">
                <Text strong>{message.role === 'assistant' ? 'DocuMind' : 'Siz'}</Text>
                <div className="message-bubble">{message.text}</div>
              </div>
            </div>
          ))}
        </div>
        <form className="chat-composer" onSubmit={handleSubmit}>
          <Input
            aria-label="Mesajınız"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Belgeleriniz hakkında bir soru yazın..."
            size="large"
          />
          <Button type="primary" htmlType="submit" size="large" icon={<SendOutlined />} aria-label="Gönder" />
        </form>
        <Text className="composer-note">Demo arayüzü · Mesajlar kaydedilmez</Text>
      </Card>
    </div>
  )
}
