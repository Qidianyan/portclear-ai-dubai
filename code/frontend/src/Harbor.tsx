export default function Harbor() {
  return (
    <svg
      viewBox="0 0 660 144"
      aria-hidden="true"
      className="harbor"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.15"
      strokeLinejoin="round"
    >
      <defs>
        <pattern id="box" width="24" height="11" patternUnits="userSpaceOnUse">
          <rect x=".6" y=".6" width="22.8" height="9.8" fill="#F8F9FA" />
          <path d="M4 2v7m4-7v7m4-7v7m4-7v7m4-7v7" opacity=".28" />
        </pattern>
        <g id="crane">
          <path
            d="M0 0h12v-6h-3l10-53h24L54-6h-4v6h13v-6h-3L49-63H14L4-6H0Z"
            fill="#f8f9fa"
          />
          <path d="M12-28h42M14-34h39M17-61l34 31M46-61 12-30M18-63v-40h5l20 41m-73-4h155v5H-30zm0 0 50-37 96 37m-51 0-44-37m70 42v27m8-27v27m-12 0h16v3H87z" />
          <rect x="-28" y="-61" width="19" height="8" fill="currentColor" />
        </g>
      </defs>
      <circle cx="460" cy="69" r="56" fill="#deebed" stroke="none" />
      <path
        d="M0 122h660M65 127h100m-66 5h90m-66 4h17m47-9h123m70 7h126m6-6h110m-67 6h88m-410-3h111m-58 6h93M501 22l7-2 4 3 6-5m8-5 5 1 7-5M100 32l6 2 8-4"
        opacity=".6"
      />
      <g opacity=".42">
        <path d="M24 121V97h12V83h9v38m8 0V90h24v31m9 0V77h11v44m19 0V66h9v55m19 0V85h43v36m-81 0V54h4V27l3 28v66M4 120l69-19 79 14m366 5V80h46v41m32-1V93h30v28" />
        <use href="#crane" transform="translate(562 120) scale(.68)" />
      </g>
      <use href="#crane" transform="translate(191 120)" />
      <use href="#crane" transform="translate(318 120) scale(.86)" />
      <path
        d="M253 101V74h-5v-7h41v7h-5v27M263 67V54h12v13m-7-13V43m-5 6h13m-25 22h34m-25 9h18m-18 5h18m-18 5h18"
        fill="#f8f9fa"
      />
      <path
        d="M288 99V77h48V66h96v11h48v11h48v12H216V88h24v11Z"
        fill="url(#box)"
      />
      <path
        d="M203 99h310l8-7h48l-25 29H227Z"
        fill="#0F1E2E"
        stroke="#0F1E2E"
      />
      <path d="M224 115h322m-28-12h27" stroke="#83b6bd" />
      <path d="M403 126h77m-145 4h43m-144-4h60m84 13h32" />
    </svg>
  );
}
