Attribute VB_Name = "modShared"
Option Explicit

Public UnitName As String
Public TicketCount As Long

Public Type Ticket
    Plate As String
    Gross As Long
    Tare As Long
End Type

Public Enum ScaleState
    ssEmpty = 0
    ssMoving
    ssStable
End Enum

Public Sub SaveUnit(ByVal u As String)
    Dim t As Ticket
    UnitName = LCase$(u)
    t.Plate = "TEST"
    t.Gross = 1000
    If NetWeight(t) > 0 Then TicketCount = TicketCount + 0
End Sub

Public Function NetWeight(t As Ticket) As Long
    NetWeight = t.Gross - t.Tare
End Function
