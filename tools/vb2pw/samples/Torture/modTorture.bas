Attribute VB_Name = "modTorture"
Option Explicit
Private Declare Function GetTickCount Lib "kernel32" () As Long
Public Results As New Collection
Private grid(2, 3) As Integer

Public Function Fact(ByVal n As Long) As Double
    If n <= 1 Then Fact = 1 Else Fact = n * Fact(n - 1)
End Function

Public Function Grade(ByVal score As Integer) As String
    Select Case score
        Case Is >= 90: Grade = "A"
        Case 80 To 89
            Grade = "B"
        Case 70, 71, 72 To 79
            Grade = "C"
        Case Else
            Grade = "F"
    End Select
End Function

Public Function Words(ByVal s As String) As Integer
    Dim i As Integer, n As Integer, inWord As Boolean
    For i = 1 To Len(s)
        If Mid$(s, i, 1) <> " " Then
            If Not inWord Then n = n + 1: inWord = True
        Else
            inWord = False
        End If
    Next i
    Words = n
End Function

Public Function SumAll(ParamArray nums() As Variant) As Double
    Dim v As Variant, total As Double
    For Each v In nums
        total = total + v
    Next
    SumAll = total
End Function

Public Function Greet(Optional ByVal who As String = "World", Optional ByVal loud As Boolean) As String
    Greet = "Hello, " & who & IIf(loud, "!", ".")
End Function

Public Function Grow() As Integer
    Dim a() As Integer, i As Integer
    ReDim a(2)
    a(0) = 5: a(1) = 6: a(2) = 7
    ReDim Preserve a(4)
    a(4) = 9
    Grow = a(0) + a(4) + UBound(a)
End Function

Public Function Maths() As String
    Dim r As String
    r = (7 \ 2) & "," & (7 Mod 3) & "," & (2 ^ 3 ^ 2) & "," & (-2 ^ 2) & "," & (&HFF + &O10)
    r = r & "," & (5 > 3 Xor 2 > 1) & "," & (Not 1 = 2)
    Maths = r
End Function

Public Function Loops() As Long
    Dim i As Long, n As Long
    i = 0
    Do Until i >= 10
        i = i + 1
        If i = 7 Then Exit Do
    Loop
    n = i
    While n < 20
        n = n + 5
    Wend
    Do
        n = n + 1
    Loop While n < 25
    Loops = n
End Function

Public Function Grid2D() As Integer
    Dim r As Integer, c As Integer
    For r = 0 To 2
        For c = 0 To 3
            grid(r, c) = r * 10 + c
        Next c
    Next r
    Grid2D = grid(2, 3)
End Function

Public Function Strs() As String
    Dim s As String
    s = "The quick brown fox"
    Strs = UCase(Left$(s, 3)) & "|" & Right(s, 3) & "|" & InStr(s, "quick") & "|" & _
           Replace(s, " ", "_") & "|" & Format(3.14159, "0.00") & "|" & Format(1234567, "#,##0") & _
           "|" & Format(0.256, "0%") & "|" & Trim$("  x  ") & "|" & Len(s) & "|" & ("a" Like "[a-c]") & _
           "|" & Val("12.5abc") & "|" & CInt(2.5) & "|" & CInt(3.5)
End Function

Public Sub Collect()
    Results.Add "one"
    Results.Add "two", "k2"
    Debug.Print "count"; Results.Count
End Sub

Public Function Jumpy() As Integer
    Dim x As Integer
    x = 1
    If x = 1 Then GoTo Skip
    x = 2
Skip:
    Jumpy = x
End Function

Public Function Ticks() As Long
    Ticks = GetTickCount()
End Function

Public Function Kinds() As String
    Dim c As New Collection
    Dim r As String
    If TypeOf c Is Collection Then r = "coll"
    If Not TypeOf c Is TextBox Then r = r & ",notbox"
    Kinds = r
End Function
