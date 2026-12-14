VERSION 5.00
Object = "{BDC217C8-ED16-11CD-956C-0000C04E4C0A}#1.1#0"; "TABCTL32.OCX"
Object = "{831FDD16-0C5C-11D2-A9FC-0000F8754DA1}#2.0#0"; "MSCOMCTL.OCX"
Begin VB.Form frmSettings 
   BorderStyle     =   3  'Fixed Dialog
   Caption         =   "Settings"
   ClientHeight    =   3600
   ClientLeft      =   45
   ClientTop       =   330
   ClientWidth     =   4800
   ScaleHeight     =   3600
   ScaleWidth      =   4800
   Begin TabDlg.SSTab tabMain 
      Height          =   2655
      Left            =   120
      TabIndex        =   0
      Top             =   120
      Width           =   4575
      _ExtentX        =   8070
      _ExtentY        =   4683
      _Version        =   393216
      Tabs            =   2
      TabHeight       =   520
      TabCaption(0)   =   "Units"
      TabPicture(0)   =   "frmSettings.frx":0000
      Tab(0).ControlEnabled=   -1  'True
      Tab(0).Control(0)=   "cboUnits"
      Tab(0).Control(1)=   "hsbDamping"
      Tab(0).Control(2)=   "lblDamping"
      Tab(0).ControlCount=   3
      TabCaption(1)   =   "Chart"
      TabPicture(1)   =   "frmSettings.frx":001C
      Tab(1).ControlEnabled=   0   'False
      Tab(1).Control(0)=   "picChart"
      Tab(1).ControlCount=   1
      Begin VB.PictureBox picChart 
         BackColor       =   &H00FFFFFF&
         Height          =   1815
         Left            =   -74880
         ScaleHeight     =   1755
         ScaleWidth      =   4155
         TabIndex        =   4
         Top             =   480
         Width           =   4215
      End
      Begin VB.ComboBox cboUnits 
         Height          =   315
         ItemData        =   "frmSettings.frx":0038
         Left            =   240
         List            =   "frmSettings.frx":003A
         Style           =   2  'Dropdown List
         TabIndex        =   1
         Top             =   600
         Width           =   1935
      End
      Begin VB.HScrollBar hsbDamping 
         Height          =   255
         LargeChange     =   10
         Left            =   240
         Max             =   100
         TabIndex        =   2
         Top             =   1440
         Value           =   25
         Width           =   3975
      End
      Begin VB.Label lblDamping 
         Caption         =   "Damping: 25"
         Height          =   255
         Left            =   240
         TabIndex        =   3
         Top             =   1080
         Width           =   2295
      End
   End
   Begin MSComctlLib.ProgressBar prgFill 
      Height          =   255
      Left            =   120
      TabIndex        =   7
      Top             =   2880
      Width           =   2535
      _ExtentX        =   4471
      _ExtentY        =   450
      _Version        =   393216
      Appearance      =   1
      Max             =   100
   End
   Begin VB.CommandButton cmdOK 
      Caption         =   "OK"
      Height          =   375
      Left            =   2400
      TabIndex        =   5
      Top             =   3120
      Width           =   1095
   End
   Begin VB.CommandButton cmdCancel 
      Cancel          =   -1  'True
      Caption         =   "Cancel"
      Height          =   375
      Left            =   3600
      TabIndex        =   6
      Top             =   3120
      Width           =   1095
   End
   Begin MSComDlg.CommonDialog dlgFile 
      Left            =   120
      Top             =   3000
   End
End
Attribute VB_Name = "frmSettings"
Option Explicit

Private Sub Form_Load()
    Dim i As Integer
    cboUnits.ListIndex = IIf(UnitName = "kg", 1, 0)
    For i = 0 To 100 Step 25
        prgFill.Value = i
    Next
    DrawChart
End Sub

Private Sub hsbDamping_Change()
    lblDamping.Caption = "Damping: " & hsbDamping.Value
End Sub

Private Sub hsbDamping_Scroll()
    hsbDamping_Change
End Sub

Private Sub tabMain_Click(PreviousTab As Integer)
    If tabMain.Tab = 1 Then DrawChart
End Sub

Private Sub DrawChart()
    Dim x As Integer, y As Single
    picChart.Cls
    picChart.Line (0, 50)-(270, 50), RGB(200, 200, 200)
    For x = 0 To 270 Step 10
        y = 50 - 40 * Sin(x / 20)
        picChart.PSet (x, y), vbBlue
    Next x
    picChart.Circle (135, 50), 20, vbRed
    picChart.Line (10, 10)-(60, 30), vbGreen, BF
    picChart.Print "Damping"; hsbDamping.Value
End Sub

Private Sub cmdOK_Click()
    UnitName = cboUnits.Text
    SaveUnit UnitName
    Unload Me
End Sub

Private Sub cmdCancel_Click()
    dlgFile.ShowOpen
    Unload Me
End Sub
