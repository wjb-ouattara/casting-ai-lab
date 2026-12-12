// Icônes Lucide (lucide-react, licence ISC), celles de la maquette. Les noms locaux restent stables :
// changer d'icône ne demande de modifier que ce fichier. Taille par défaut 18 px, surchargeable par width/height.
import {
  AlignLeft, Atom, Box, ChartColumn, Check, ChevronDown, ChevronRight, CircleCheck, CircleHelp, Clock, Database,
  Factory, Pause,
  FileText, Image, Info, Layers, Lightbulb, Maximize, Minus, Moon, Network, PanelTop, Play, Plus, Scan, ScanQrCode,
  Search, Settings, ShieldCheck, Sparkles, Split, Sun, Timer, TriangleAlert, Upload, WifiOff, Zap,
} from "lucide-react";

const wrap = (Icon, defaults = {}) => {
  const Wrapped = (p) => <Icon width={18} height={18} strokeWidth={2} aria-hidden="true" {...defaults} {...p} />;
  Wrapped.displayName = Icon.displayName;
  return Wrapped;
};

export const SearchIcon = wrap(Search);
export const BarsIcon = wrap(ChartColumn);
export const BoltIcon = wrap(Zap);
export const AlertIcon = wrap(TriangleAlert);
export const ReportIcon = wrap(FileText);
export const GearIcon = wrap(Settings);
export const InfoIcon = wrap(Info);
export const SparkleIcon = wrap(Sparkles);
export const SunIcon = wrap(Sun);
export const MoonIcon = wrap(Moon);
export const CubeIcon = wrap(Box);
export const ShieldCheckIcon = wrap(ShieldCheck);
export const TimerIcon = wrap(Timer);
export const DatabaseIcon = wrap(Database);
export const AlignIcon = wrap(AlignLeft);
export const GridIcon = wrap(ScanQrCode);
export const PanelIcon = wrap(PanelTop);
export const ClockIcon = wrap(Clock);
export const ScanIcon = wrap(Scan);
export const NetworkIcon = wrap(Network);
export const AtomIcon = wrap(Atom);
export const LayersIcon = wrap(Layers);
export const CheckBold = wrap(Check, { strokeWidth: 3 });
export const CheckIcon = wrap(CircleCheck);
export const SplitIcon = wrap(Split);
export const QuestionIcon = wrap(CircleHelp);
export const BulbIcon = wrap(Lightbulb);
export const ImageIcon = wrap(Image);
export const PlayIcon = wrap(Play);
export const PauseIcon = wrap(Pause);
export const FactoryIcon = wrap(Factory);
export const MinusIcon = wrap(Minus);
export const PlusIcon = wrap(Plus);
export const ExpandIcon = wrap(Maximize);
export const ChevronIcon = wrap(ChevronRight);
export const ChevronDownIcon = wrap(ChevronDown);
export const OfflineIcon = wrap(WifiOff);
export const UploadIcon = wrap(Upload);
