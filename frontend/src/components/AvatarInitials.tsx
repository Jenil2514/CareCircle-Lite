interface AvatarInitialsProps {
  name: string;
  color: string;
  size?: "xs" | "sm" | "md" | "lg";
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

const SIZE_CLASSES: Record<NonNullable<AvatarInitialsProps["size"]>, string> = {
  xs: "h-6 w-6 text-[11px]",
  sm: "h-9 w-9 text-sm",
  md: "h-10 w-10 text-sm",
  lg: "h-12 w-12 text-base",
};

export function AvatarInitials({
  name,
  color,
  size = "md",
}: AvatarInitialsProps) {
  return (
    <span
      aria-hidden="true"
      className={`inline-flex shrink-0 items-center justify-center rounded-full font-bold text-white shadow-xs select-none ${SIZE_CLASSES[size]}`}
      style={{ backgroundColor: color || "#2563EB" }}
    >
      {getInitials(name)}
    </span>
  );
}
