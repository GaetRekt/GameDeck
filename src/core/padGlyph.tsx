/** A button of the pad drawn as Steam draws it (its own glyph files), never as a letter in the text: the console theme's
 * PlayStation option swaps the same files, so a hint follows the controller in hand (« L1/R1 » was written in front of an Xbox controller). Only for a hint that Steam's legend cannot carry. */
const FILES = { a: 'shared_color_button_a', b: 'shared_color_button_b', x: 'shared_color_button_x', y: 'shared_color_button_y',
  lb: 'xbox_lb', rb: 'xbox_rb', lt: 'xbox_lt', rt: 'xbox_rt' } as const;
export type PadButton = keyof typeof FILES;
export function Pad({ b }: { b: PadButton }) {
  return <img data-gd-pad={b} src={`/steaminputglyphs/${FILES[b]}.svg`} alt={b.toUpperCase()} style={{ height: '1.4em', width: 'auto', verticalAlign: 'middle', margin: '0 .2em' }} />;
}
