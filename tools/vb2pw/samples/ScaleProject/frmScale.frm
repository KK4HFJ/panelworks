VERSION 5.00
Object = "{648A5603-2C6E-101B-82B6-000000000014}#1.1#0"; "MSCOMM32.OCX"
Begin VB.Form frmScale 
   BackColor       =   &H00E0E0E0&
   BorderStyle     =   1  'Fixed Single
   Caption         =   "Truck Scale - Recycling Yard"
   ClientHeight    =   5400
   ClientLeft      =   45
   ClientTop       =   615
   ClientWidth     =   7200
   LinkTopic       =   "Form1"
   MaxButton       =   0   'False
   ScaleHeight     =   5400
   ScaleWidth      =   7200
   StartUpPosition =   2  'CenterScreen
   Begin MSCommLib.MSComm MSComm1 
      Left            =   6480
      Top             =   4680
      _ExtentX        =   1005
      _ExtentY        =   1005
      _Version        =   393216
      CommPort        =   2
      DTREnable       =   -1  'True
      RThreshold      =   1
      Settings        =   "9600,n,8,1"
   End
   Begin VB.Timer tmrPoll 
      Interval        =   1000
      Left            =   6000
      Top             =   4680
   End
   Begin VB.Frame fraMaterial 
      BackColor       =   &H00E0E0E0&
      Caption         =   "Material"
      Height          =   1695
      Left            =   240
      TabIndex        =   6
      Top             =   1560
      Width           =   2655
      Begin VB.OptionButton optMat 
         BackColor       =   &H00E0E0E0&
         Caption         =   "Aluminum"
         Height          =   255
         Index           =   2
         Left            =   240
         TabIndex        =   9
         Top             =   1200
         Width           =   2175
      End
      Begin VB.OptionButton optMat 
         BackColor       =   &H00E0E0E0&
         Caption         =   "Copper"
         Height          =   255
         Index           =   1
         Left            =   240
         TabIndex        =   8
         Top             =   840
         Width           =   2175
      End
      Begin VB.OptionButton optMat 
         BackColor       =   &H00E0E0E0&
         Caption         =   "Steel"
         Height          =   255
         Index           =   0
         Left            =   240
         TabIndex        =   7
         Top             =   480
         Value           =   -1  'True
         Width           =   2175
      End
   End
   Begin VB.ListBox lstTickets 
      Height          =   2205
      ItemData        =   "frmScale.frx":0000
      Left            =   3120
      List            =   "frmScale.frx":0006
      TabIndex        =   5
      Top             =   1560
      Width           =   3855
   End
   Begin VB.CommandButton cmdWeigh 
      Caption         =   "&Weigh"
      Default         =   -1  'True
      Height          =   495
      Left            =   240
      TabIndex        =   3
      Top             =   3480
      Width           =   1215
   End
   Begin VB.CommandButton cmdClear 
      Caption         =   "&Clear"
      Height          =   495
      Left            =   1680
      TabIndex        =   4
      Top             =   3480
      Width           =   1215
   End
   Begin VB.TextBox txtPlate 
      Height          =   315
      Left            =   1080
      MaxLength       =   10
      TabIndex        =   2
      Top             =   1080
      Width           =   1815
   End
   Begin VB.CheckBox chkLog 
      BackColor       =   &H00E0E0E0&
      Caption         =   "Log to file"
      Height          =   255
      Left            =   240
      TabIndex        =   10
      Top             =   4200
      Value           =   1  'Checked
      Width           =   1695
   End
   Begin VB.Shape shpLamp 
      BackColor       =   &H00808080&
      BackStyle       =   1  'Opaque
      Height          =   375
      Index           =   0
      Left            =   4560
      Shape           =   3  'Circle
      Top             =   240
      Width           =   375
   End
   Begin VB.Shape shpLamp 
      BackColor       =   &H00808080&
      BackStyle       =   1  'Opaque
      Height          =   375
      Index           =   1
      Left            =   5040
      Shape           =   3  'Circle
      Top             =   240
      Width           =   375
   End
   Begin VB.Line linSep 
      BorderColor     =   &H00808080&
      X1              =   240
      X2              =   6960
      Y1              =   960
      Y2              =   960
   End
   Begin VB.TextBox txtNotes 
      Height          =   615
      Left            =   240
      MultiLine       =   -1  'True
      ScrollBars      =   2  'Vertical
      TabIndex        =   12
      Text            =   "Driver notes"
      ToolTipText     =   "Anything the driver says about the load"
      Top             =   4560
      Width           =   2655
   End
   Begin VB.Label lblNote 
      BackStyle       =   0  'Transparent
      Caption         =   "Weigh trucks in and out; the scale must read stable before a ticket prints."
      Height          =   615
      Left            =   3120
      TabIndex        =   13
      Top             =   4560
      Width           =   2175
   End
   Begin VB.Label lblPlate 
      BackStyle       =   0  'Transparent
      Caption         =   "Plate:"
      Height          =   255
      Left            =   240
      TabIndex        =   1
      Top             =   1110
      Width           =   735
   End
   Begin VB.Label lblWeight 
      Alignment       =   1  'Right Justify
      BackColor       =   &H00000000&
      Caption         =   "0"
      BeginProperty Font 
         Name            =   "Courier New"
         Size            =   24
         Charset         =   0
         Weight          =   700
         Underline       =   0   'False
         Italic          =   0   'False
         Strikethrough   =   0   'False
      EndProperty
      ForeColor       =   &H0000FF00&
      Height          =   615
      Left            =   240
      TabIndex        =   0
      Top             =   240
      Width           =   3975
   End
   Begin VB.Label lblStatus 
      BackStyle       =   0  'Transparent
      Caption         =   "Waiting for scale..."
      Height          =   255
      Left            =   3120
      TabIndex        =   11
      Top             =   4200
      Width           =   3855
   End
   Begin VB.Menu mnuFile 
      Caption         =   "&File"
      Begin VB.Menu mnuFileSettings 
         Caption         =   "&Settings..."
         Shortcut        =   ^S
      End
      Begin VB.Menu mnuFileSep1 
         Caption         =   "-"
      End
      Begin VB.Menu mnuFileExit 
         Caption         =   "E&xit"
      End
   End
   Begin VB.Menu mnuHelp 
      Caption         =   "&Help"
      Begin VB.Menu mnuHelpAbout 
         Caption         =   "&About"
         Shortcut        =   {F1}
      End
   End
End
Attribute VB_Name = "frmScale"
Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = False
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Explicit

Private mWeight As Long
Private mStable As Boolean
Private mBuffer As String
Private mTotals(2) As Double
Const MIN_WEIGHT = 2000

Private Sub Form_Load()
    Dim i As Integer
    mWeight = 0
    For i = 0 To shpLamp.UBound
        shpLamp(i).FillColor = vbRed
    Next i
    lblStatus.Caption = "Port COM" & MSComm1.CommPort & " at " & MSComm1.Settings
    LoadSettings
End Sub

Private Sub MSComm1_OnComm()
    Dim s As String
    If MSComm1.CommEvent = comEvReceive Then
        s = MSComm1.Input
        ParseWeight s
    End If
End Sub

Private Sub ParseWeight(ByVal line As String)
    Dim w As String
    ' format: ST,GS,+012345 lb
    If Len(line) < 10 Then Exit Sub
    mStable = (Left$(line, 2) = "ST")
    w = Mid$(line, 7, 7)
    mWeight = Val(w)
    lblWeight = Format(mWeight, "#,##0")
    If mStable Then
        shpLamp(0).FillColor = vbGreen
    Else
        shpLamp(0).FillColor = &HFFFF&
    End If
End Sub

Private Sub cmdWeigh_Click()
    Dim msg As String, mat As String
    On Error GoTo WeighErr
    If Trim(txtPlate.Text) = "" Then
        MsgBox "Enter the truck's plate first.", vbExclamation, "Weigh"
        txtPlate.SetFocus
        Exit Sub
    End If
    If mWeight < MIN_WEIGHT Then
        If MsgBox("Weight is under " & MIN_WEIGHT & " lb. Weigh anyway?", vbYesNo + vbQuestion) = vbNo Then
            Exit Sub
        End If
    End If
    Screen.MousePointer = vbHourglass
    mat = MaterialName()
    Select Case mat
        Case "Steel"
            mTotals(0) = mTotals(0) + mWeight
        Case "Copper", "Brass"
            mTotals(1) = mTotals(1) + mWeight
        Case Else
            mTotals(2) = mTotals(2) + mWeight
    End Select
    msg = UCase$(txtPlate) & vbTab & mat & vbTab & Format(mWeight, "0") & " lb"
    lstTickets.AddItem msg, 0
    TicketCount = TicketCount + 1
    If chkLog.Value = vbChecked Then WriteLog msg
    txtPlate = ""
    Screen.MousePointer = vbDefault
    Exit Sub
WeighErr:
    MsgBox "Couldn't record the ticket: " & Err.Description, vbCritical
End Sub

Private Function MaterialName() As String
    Dim i As Integer
    MaterialName = "Unknown"
    For i = 0 To optMat.UBound
        If optMat(i).Value Then
            MaterialName = optMat(i).Caption
            Exit Function
        End If
    Next
End Function

Private Sub WriteLog(ByVal text As String)
    Dim fnum As Integer
    fnum = FreeFile
    Open App.Path & "\scale.log" For Append As #fnum
    Print #fnum, Format(Now, "yyyy-mm-dd hh:nn:ss"); vbTab; text
    Close #fnum
End Sub

Private Sub cmdClear_Click()
    Dim i As Integer
    If lstTickets.ListCount = 0 Then Exit Sub
    For i = lstTickets.ListCount - 1 To 0 Step -1
        lstTickets.RemoveItem i
    Next
    Erase mTotals
    lblStatus = "Cleared " & Time
End Sub

Private Sub optMat_Click(Index As Integer)
    lblStatus.Caption = "Material: " & optMat(Index).Caption
End Sub

Private Sub shpLamp_Click(Index As Integer)
    Beep
End Sub

Private Sub tmrPoll_Timer()
    Static ticks As Long
    ticks = ticks + 1
    shpLamp(1).FillColor = IIf(ticks Mod 2 = 0, vbYellow, &H808080)
    If MSComm1.PortOpen = False Then lblStatus = "Port closed (" & ticks & ")"
End Sub

Private Sub txtPlate_KeyPress(KeyAscii As Integer)
    KeyAscii = Asc(UCase$(Chr$(KeyAscii)))
End Sub

Private Sub txtPlate_KeyDown(KeyCode As Integer, Shift As Integer)
    If KeyCode = vbKeyEscape Then txtPlate = ""
End Sub

Private Sub lstTickets_DblClick()
    With lstTickets
        If .ListIndex >= 0 Then MsgBox .List(.ListIndex), vbInformation, "Ticket"
    End With
End Sub

Private Sub mnuFileSettings_Click()
    frmSettings.Show vbModal
    LoadSettings
End Sub

Private Sub mnuFileExit_Click()
    Unload Me
End Sub

Private Sub mnuHelpAbout_Click()
    MsgBox App.Title & vbCrLf & "Converted from VB6", vbInformation
End Sub

Private Sub Form_Unload(Cancel As Integer)
    If MsgBox("Quit?", vbYesNo) = vbNo Then Cancel = 1
End Sub

Private Sub Form_Resize()
    lblWeight.Width = Me.ScaleWidth - 480
End Sub

Private Sub LoadSettings()
    Dim n As Integer
    n = 0
    Do While n < 3
        n = n + 1
    Loop
    Do
        n = n - 1
    Loop Until n <= 0
    lblStatus.Caption = "Units: " & UnitName
End Sub
