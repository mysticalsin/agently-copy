/* Regenerate the checked-in open-source symbols from the local Lucide package. */
const fs = require('node:fs')
const path = require('node:path')
const lucide = require('lucide')
const names = `
Search ChevronDown ChevronUp ChevronLeft ChevronRight ChevronsUpDown ArrowDown ArrowUp ArrowLeft ArrowRight ArrowUpRight
PanelLeft PanelRight Bot LayoutDashboard LayoutGrid Brain Shapes Store Bug Settings Settings2 SlidersHorizontal ListFilter
Plus X Command Mic MicOff Square Shield Check CheckCheck Ellipsis EllipsisVertical PlusCircle CirclePlus GripVertical Grip
Activity Globe Monitor Folder Mail MessageCircle Repeat WandSparkles Gauge SquareArrowOutUpRight Minimize2 Maximize2
Columns2 Copy Clipboard List ClipboardList ListChecks Sparkles Inbox LoaderCircle CalendarDays CalendarClock Timer
UserRound UsersRound UserRoundPlus UserRoundCheck UserPlus Palette Bell Laptop Plug Building2 CreditCard Lock LockKeyhole
RefreshCw RotateCw RotateCcw TriangleAlert CircleAlert Info CircleHelp Hash FolderOpen FolderPlus File FilePlus FileText
FileImage FileMusic FileVideo FileCode CodeXml Music Video Image Images Braces StickyNote Upload Download Trash2 Archive ArchiveRestore
Eye EyeOff Pencil SquarePen BookOpen Bookmark Share2 ExternalLink Pause Play Clock3 CircleCheck CircleX CircleDot Dot
Filter CheckSquare SquareCheck SquareDashed ListTodo FileSearch Send Paperclip AlignLeft Pin PinOff UserRoundCog
Briefcase Workflow Lightbulb House Files CaseSensitive UserRoundSearch ScanText Notebook FolderSync Heading WrapText Sun Moon SunMedium Volume2 VolumeX AudioLines AudioWaveform Phone Smartphone Link Link2 Unlink Cable LaptopMinimal
Radio Bluetooth Server Cloud WifiOff Wifi ArrowLeftRight MoveHorizontal MoveVertical MoveUp MoveDown Move
Boxes Box Blocks Database DatabaseZap MapPin Contact Network MessageSquare MessagesSquare BotMessageSquare MousePointerClick MousePointer2
Calendar Table2 ChartNoAxesColumn ChartNoAxesCombined ChartPie Presentation GitBranch GitFork ScrollText
ReceiptText NotebookText Target Megaphone BadgeCheck BriefcaseBusiness HandCoins Landmark BookMarked Headphones
Smile Zap Star Wand2 KeyRound GlobeLock ShieldCheck CloudOff HardDrive Radar History BadgeDollarSign BadgeHelp
Terminal SquareTerminal SquareStack ListPlus CircleStop Expand Shrink ChevronsRight Library Factory AtSign Package
ScreenShare PencilLine Trash User Circle ArrowDownToLine Minus CircleMinus PenTool Feather PlusSquare SquarePlus
Utensils Heart Calculator CalendarCheck ClipboardCheck Tag Camera ChartColumn Coffee Trophy LayoutPanelLeft
Undo2 Redo2 Power FolderSearch BookText Newspaper Link2Off FileUp Repeat2 BadgePercent AlarmClock Waypoints Hourglass
`.trim().split(/\s+/)
const symbols = []
for (const name of new Set(names)) {
  if (!lucide[name]) {
    console.warn('Unavailable icon', name)
    continue
  }
  const shapes = lucide[name].map(([tag, props]) => {
    const attributes = Object.entries(props).map(([k,v]) => k+'="'+v+'"').join(' ')
    return '<'+tag+' '+attributes+'/>'
  })
  symbols.push('<symbol id="'+name+'" viewBox="0 0 24 24">'+shapes.join('')+'</symbol>')
}
const dest = path.resolve(__dirname, '../web')
fs.writeFileSync(path.join(dest,'symbols.svg'), '<svg xmlns="http://www.w3.org/2000/svg">\n<!-- Lucide and Feather. See icons.LICENSE.txt. -->\n'+symbols.join('\n')+'\n</svg>\n')
fs.copyFileSync(path.resolve(path.dirname(require.resolve('lucide')),'../../LICENSE'),path.join(dest,'icons.LICENSE.txt'))
