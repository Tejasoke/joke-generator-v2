import {
  Smile,
  Flame,
  Skull,
  MessageSquare,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'

export const JOKE_STYLES = [
  {
    key: 'Normal',
    label: 'Standard',
    desc: 'General humor',
    Icon: Smile,
  },
  {
    key: 'Pun',
    label: 'Pun',
    desc: 'Wordplay & wit',
    Icon: Sparkles,
  },
  {
    key: 'Sarcastic',
    label: 'Sarcasm',
    desc: 'Deadpan & ironic',
    Icon: MessageSquare,
  },
  {
    key: 'Roast',
    label: 'Roast',
    desc: 'Sharp personal burn',
    Icon: Flame,
  },
  {
    key: 'Brutal',
    label: 'Dark',
    desc: 'Cynical & dry',
    Icon: Skull,
  },
  {
    key: 'Adult',
    label: 'Uncensored',
    desc: '18+ unrestricted',
    Icon: ShieldAlert,
  },
]

export function getStyleMeta(key) {
  return JOKE_STYLES.find((s) => s.key === key) || JOKE_STYLES[0]
}
