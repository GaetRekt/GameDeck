import { tr } from './i18n'; import { GD_PICTURE, gdPictureRgba } from './gdLook'; import { cxOver } from '../ui/palettes';
/** Compose a portrait fallback inside a bounded landscape; never distort the cover. */
export function steamArtworkFrame(asset: any, kind: string): Promise<any> {
  return new Promise((resolve, reject) => {
    const data=String(asset?.base64||''),type=String(asset?.image_type||'');
    if(!data||data.length>8*1024*1024||!['png','jpg','jpeg','webp'].includes(type)){reject(Error(tr('Illustration invalide ou trop volumineuse','Invalid or too large artwork')));return;}
    const image = new Image();
    image.onload = () => {
      try {
        // The hero's band (1920 × 620): a cover framed there, never stretched over the whole screen.
        const cw=kind==='cover'?600:kind==='hero'?1920:920,ch=kind==='cover'?900:kind==='hero'?620:430;
        const canvas = document.createElement('canvas'); canvas.width = cw; canvas.height = ch;
        const ctx = canvas.getContext('2d'); if (!ctx) throw Error(tr('Canvas indisponible','Canvas unavailable'));
        const w = image.naturalWidth, h = image.naturalHeight;
        if (!(w > 0 && h > 0)) throw Error(tr('Illustration vide','Empty artwork'));
        // A canvas reads no CSS variable: values (core/gdLook.ts GD_PICTURE), the ink lit by 12 % of the text; 53 % of it lit by 4 % over the blur.
        ctx.fillStyle = cxOver(GD_PICTURE.text, GD_PICTURE.ink, 0.12); ctx.fillRect(0, 0, cw, ch);
        const fill = Math.max(cw / w, ch / h);
        ctx.filter = 'blur(24px)'; ctx.drawImage(image, (cw-w*fill)/2, (ch-h*fill)/2, w*fill, h*fill);
        ctx.filter = 'none'; ctx.fillStyle = gdPictureRgba(cxOver(GD_PICTURE.text, GD_PICTURE.ink, 0.04), 0.53); ctx.fillRect(0, 0, cw, ch);
        const fit = Math.min((cw-40) / w, (ch-32) / h);
        ctx.drawImage(image, (cw-w*fit)/2, (ch-h*fit)/2, w*fit, h*fit);
        const title=String(asset.title||'').replace(/\s+/g,' ').trim().slice(0,240);
        if(kind==='header'&&title){
          let size=42,lines:string[]=[];
          for(;size>=18;size-=2){
            ctx.font=`700 ${size}px 'Motiva Sans', Arial, sans-serif`;lines=[''];
            for(const ch of title){const at=lines.length-1;if(ctx.measureText(lines[at]+ch).width>cw-64)lines.push(ch);else lines[at]+=ch;}
            if(lines.length<=3)break;
          }
          const step=size+6,top=ch-lines.length*step-32,shade=ctx.createLinearGradient(0,top-24,0,ch);
          shade.addColorStop(0,gdPictureRgba(GD_PICTURE.ink,0));shade.addColorStop(1,gdPictureRgba(GD_PICTURE.ink,0.93));ctx.fillStyle=shade;ctx.fillRect(0,top-24,cw,ch-top+24);
          ctx.fillStyle=GD_PICTURE.text;ctx.textAlign='center';ctx.textBaseline='top';
          lines.forEach((line,i)=>ctx.fillText(line.trim(),cw/2,top+i*step,cw-64));
        }
        // A framed picture has no transparency: a JPEG weighs a tenth of the PNG Steam would otherwise keep.
        const base64 = canvas.toDataURL('image/jpeg',0.9).split(',')[1];
        if (!base64 || base64.length > 8*1024*1024) throw Error(tr('Illustration trop volumineuse','Artwork too large'));
        resolve({...asset, image_type: 'jpg', base64});
      } catch (error) { reject(error); }
    };
    image.onerror = () => reject(Error(tr('Décodage de la jaquette impossible','Could not decode the cover')));
    image.src = `data:image/${asset.image_type};base64,${asset.base64}`;
  });
}
