import { InboxOutlined, UploadOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Collapse, Progress, Tag, Typography, Upload, message } from 'antd'
import type { UploadProps } from 'antd'
import axios from 'axios'
import { useState } from 'react'
import type { ApiErrorResponse, DocumentExtractionResponse } from '../lib/documents'
import { extractDocument } from '../lib/documents'

const { Dragger } = Upload
const { Title, Text } = Typography
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

function formatFileSize(size: number): string {
  return size < 1024 * 1024
    ? `${(size / 1024).toFixed(1)} KB`
    : `${(size / (1024 * 1024)).toFixed(2)} MB`
}

function getUploadErrorMessage(error: unknown): string {
  if (!axios.isAxiosError<ApiErrorResponse>(error)) {
    return 'PDF işlenirken beklenmeyen bir hata oluştu.'
  }

  if (!error.response) {
    return 'Backend sunucusuna bağlanılamadı. Sunucunun çalıştığını kontrol edin.'
  }

  const detail = error.response.data?.detail
  switch (detail) {
    case 'Uploaded file is empty.':
      return 'Seçilen dosya boş.'
    case 'The uploaded file is not a valid PDF.':
      return 'Dosya geçerli veya okunabilir bir PDF değil.'
    case 'Password-protected PDFs are not supported.':
      return 'Şifre korumalı PDF dosyaları desteklenmiyor.'
    case 'File must be 10 MB or smaller.':
      return 'Dosya boyutu 10 MB sınırını aşıyor.'
    case 'PDF cannot contain more than 100 pages.':
      return 'PDF en fazla 100 sayfa içerebilir.'
    default:
      if (error.response.status === 413) return 'Dosya boyutu 10 MB sınırını aşıyor.'
      if (error.response.status === 422) return 'Yükleme isteği doğrulanamadı. Bir PDF dosyası seçin.'
      return 'PDF yüklenemedi. Lütfen tekrar deneyin.'
  }
}

export default function DocumentsPage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [result, setResult] = useState<DocumentExtractionResponse | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [messageApi, contextHolder] = message.useMessage()

  const uploadProps: UploadProps = {
    accept: '.pdf,application/pdf',
    maxCount: 1,
    showUploadList: false,
    beforeUpload: (file) => {
      const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
      if (!isPdf) {
        void messageApi.error('Lütfen bir PDF dosyası seçin.')
        return Upload.LIST_IGNORE
      }

      if (file.size > MAX_FILE_SIZE_BYTES) {
        void messageApi.error('PDF dosyası 10 MB sınırını aşamaz.')
        return Upload.LIST_IGNORE
      }

      setSelectedFile(file)
      setResult(null)
      setUploadProgress(0)
      return false
    },
  }

  async function handleUpload() {
    if (!selectedFile || uploading) return

    setUploading(true)
    setUploadProgress(0)
    setResult(null)
    try {
      const response = await extractDocument(selectedFile, setUploadProgress)
      setResult(response)
      void messageApi.success('PDF yüklendi ve metni çıkarıldı.')
    } catch (error: unknown) {
      void messageApi.error(getUploadErrorMessage(error))
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="page-stack">
      {contextHolder}
      <div className="page-heading">
        <Text className="eyebrow">KAYNAK KÜTÜPHANESİ</Text>
        <Title level={2}>Belgeler</Title>
        <Text className="muted-copy">PDF dosyalarınızdan sayfa bazlı metin çıkarın.</Text>
      </div>

      <Alert
        className="demo-alert"
        type="info"
        showIcon
        message="PDF geçici olarak işlenir."
        description="Dosya kalıcı olarak saklanmaz. Tarama görüntülerinden OCR ile metin çıkarma henüz desteklenmiyor."
      />

      <Card className="content-card upload-card" bordered={false}>
        <div className="section-title">
          <div>
            <Text strong>PDF ekle</Text>
            <Text className="muted-copy">En fazla 10 MB ve 100 sayfa</Text>
          </div>
        </div>
        <Dragger {...uploadProps} className="pdf-dragger">
          <p className="ant-upload-drag-icon"><InboxOutlined /></p>
          <p className="ant-upload-text">Dosyayı buraya sürükleyin veya seçmek için tıklayın</p>
          <p className="ant-upload-hint">PDF formatı · Maksimum dosya boyutu 10 MB</p>
        </Dragger>
        {selectedFile && (
          <div className="selected-file selected-file-row">
            <div className="selected-file-details">
              <Text strong>{selectedFile.name}</Text>
              <Text className="muted-copy">{formatFileSize(selectedFile.size)}</Text>
            </div>
            <Button
              type="primary"
              icon={<UploadOutlined />}
              loading={uploading}
              onClick={handleUpload}
            >
              PDF’i yükle ve işle
            </Button>
          </div>
        )}
        {uploading && <Progress percent={uploadProgress} size="small" />}
      </Card>

      {result ? (
        <Card
          className="content-card extracted-result"
          bordered={false}
          title="Çıkarılan metin"
          extra={<Tag color="purple">{result.page_count} sayfa</Tag>}
        >
          <Text className="result-filename">{result.filename}</Text>
          <Collapse
            className="page-text-list"
            items={result.pages.map((page) => ({
              key: String(page.page_number),
              label: `Sayfa ${page.page_number}`,
              children: (
                <Typography.Paragraph className="extracted-page-text">
                  {page.text || 'Bu sayfada çıkarılabilir metin bulunamadı.'}
                </Typography.Paragraph>
              ),
            }))}
          />
        </Card>
      ) : (
        <Card className="content-card empty-documents" bordered={false}>
          <div className="empty-state-mark"><InboxOutlined /></div>
          <Text strong>Henüz PDF işlenmedi</Text>
          <Text className="muted-copy">Bir PDF seçin; çıkarılan metin sayfa bazında burada gösterilecek.</Text>
        </Card>
      )}
    </div>
  )
}
