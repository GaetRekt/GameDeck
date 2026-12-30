import { tr } from './i18n';
/** Explicit release evidence only; an unknown platform is not a compatibility verdict. */
export function installSourcePlatformError(source:any):string {
  const values=source?.payload_platforms;
  return Array.isArray(values)&&values.length>0&&values.every(value=>typeof value==='string'&&['macos','mac os','mac os x','osx','os x','darwin','mac'].includes(value.trim().toLowerCase()))
    ? tr('Cette version est réservée à macOS. Choisir une édition Windows ou Linux.','This version is for macOS only. Choose a Windows or Linux edition.') : '';
}
