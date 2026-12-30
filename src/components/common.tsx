import { FaImage } from 'react-icons/fa';
import { CxIcon, cx, gdFont } from '../ui/gd';

export function Cover({ url, title }: { url?: string; title: string }) {
  return url ? (
    <img src={url} loading="lazy" decoding="async" style={{ width: '100%', height: 125, objectFit: 'cover', borderRadius: 8, marginBottom: 8 }} />
  ) : (
    <div
      style={{
        height: 95,
        borderRadius: 8,
        background: cx.surface,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        marginBottom: 8,
      }}
    >
      <FaImage />
      <span style={{ marginLeft: 6, opacity: 0.55 }}>{title}</span>
    </div>
  );
}

export function Tool({ x }: { x: any }) {
  return (
    <div style={{ padding: '5px 0', width: '100%' }}>
      <b>
        <CxIcon tone={x.available ? 'ok' : 'error'} /> {x.label || x.id}
      </b>
      {x.path && (
        <div
          title={String(x.path)}
          style={{ fontSize: gdFont.meta, opacity: 0.55, width: '100%', maxWidth: '100%', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
        >
          {x.path}
        </div>
      )}
    </div>
  );
}
