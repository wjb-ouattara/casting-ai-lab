import logo from "../assets/logo.png";
import robot from "../assets/sidebar-robot.png";
import { AlertIcon, BarsIcon, BoltIcon, FactoryIcon, GearIcon, InfoIcon, ReportIcon, SearchIcon, SparkleIcon } from "./icons";

export const NAV = [
  { id: "A", label: "Inspection", Icon: SearchIcon },
  { id: "B", label: "Comparaison", Icon: BarsIcon },
  { id: "C", label: "Few-shot", Icon: BoltIcon },
  { id: "D", label: "Erreurs", Icon: AlertIcon },
  { id: "E", label: "Rapport", Icon: ReportIcon },
  { id: "simulation", label: "Simulation", Icon: FactoryIcon },
];
export const NAV_EXTRA = [
  { id: "parametres", label: "Paramètres", Icon: GearIcon },
  { id: "apropos", label: "À propos", Icon: InfoIcon },
];

// Barre latérale fixe (logo et illustration repris de la maquette du 6 décembre 2026).
export default function Sidebar({ current }) {
  return (
    <aside className="sidebar thin-scroll flex w-full shrink-0 flex-col border-b border-line lg:fixed lg:inset-y-0 lg:left-0 lg:w-[222px] lg:overflow-y-auto lg:border-b-0 lg:border-r">
      <div className="flex items-center gap-4 px-7 pb-2 pt-6 lg:flex-col lg:items-start lg:gap-0 short:pt-4">
        <img src={logo} alt="" width="70" height="74" className="h-[60px] w-auto lg:ml-3 lg:h-[74px] short:lg:h-[58px]" />
        <div className="lg:mt-3">
          <span className="block text-[22px] font-bold leading-[1.15] tracking-[0.06em]">
            CASTING
            <br />
            AI LAB
          </span>
          <span className="mt-2 hidden text-[13px] leading-snug text-muted lg:block">
            Smart Inspection
            <br />
            for a Better Industry
          </span>
        </div>
      </div>

      <nav aria-label="Modules" className="flex gap-1.5 overflow-x-auto px-4 py-3 lg:mt-6 lg:flex-col lg:gap-1.5 lg:overflow-visible short:lg:mt-2 short:lg:gap-1">
        {NAV.map((n) => (
          <NavItem key={n.id} item={n} active={current === n.id} />
        ))}
        <span aria-hidden="true" className="mx-2 my-3 hidden h-px bg-line lg:block short:my-2" />
        {NAV_EXTRA.map((n) => (
          <NavItem key={n.id} item={n} active={current === n.id} />
        ))}
      </nav>

      <div className="mt-auto hidden lg:block">
        <img src={robot} alt="" width="219" height="194" draggable="false"
             className="block h-[194px] w-full select-none object-cover object-center short:h-[130px]" />
        <p className="m-0 mt-3 text-center text-[12px] text-ink/90 short:mt-2">
          Précision <span className="text-accent">•</span> Innovation <span className="text-accent">•</span> Excellence
        </p>
        <div aria-hidden="true" className="mx-auto mb-6 mt-4 h-[2px] w-24 rounded-full bg-accent shadow-glow-strong short:mb-4 short:mt-3" />
      </div>
    </aside>
  );
}

function NavItem({ item, active }) {
  return (
    <a
      href={`#${item.id}`}
      aria-current={active ? "page" : undefined}
      className={
        "relative flex min-h-[50px] shrink-0 items-center gap-3.5 rounded-xl px-4 text-[15px] no-underline transition-colors short:min-h-[40px] " +
        (active ? "nav-active text-white" : "text-ink/85 hover:bg-surface-2 hover:text-ink")
      }
    >
      <item.Icon width={22} height={22} />
      <span className="whitespace-nowrap">{item.label}</span>
      {active && <SparkleIcon width={14} height={14} className="ml-auto opacity-90" />}
    </a>
  );
}
