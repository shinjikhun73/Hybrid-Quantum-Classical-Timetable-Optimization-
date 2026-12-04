import { Atom, BarChart3, CalendarDays, GitCompare, LayoutDashboard, Settings, SlidersHorizontal, type LucideIcon } from 'lucide-react'

export interface NavItem { path: string; label: string; icon: LucideIcon; description: string }
export const navItems: NavItem[] = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard, description: 'Project overview and latest experiments' },
  { path: '/configuration', label: 'Problem Configuration', icon: SlidersHorizontal, description: 'Courses, lecturers, rooms, slots and constraints' },
  { path: '/generator', label: 'Timetable Generator', icon: CalendarDays, description: 'Generate and validate timetables' },
  { path: '/quantum', label: 'GAS Solver', icon: Atom, description: 'Grover Adaptive Search with adaptive threshold circuits' },
  { path: '/comparison', label: 'Algorithm Comparison', icon: GitCompare, description: 'Classical versus quantum search' },
  { path: '/analytics', label: 'Analytics & Results', icon: BarChart3, description: 'Experiment records and trends' },
  { path: '/settings', label: 'Settings', icon: Settings, description: 'Preferences and project information' },
]
