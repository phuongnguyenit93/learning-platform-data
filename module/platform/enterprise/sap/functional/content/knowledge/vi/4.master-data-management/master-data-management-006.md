# BOM, routing, work center và production version theo phạm vi triển khai

Để sản xuất một vật tư, hệ thống cần biết dùng những thành phần nào, thực hiện công đoạn gì, ở nguồn lực nào và chọn phương án nào cho lượng cùng thời điểm đang xét. Bốn đối tượng BOM, routing, work center và production version kết nối các quyết định này.

SAP functional không chỉ kiểm tra mỗi đối tượng đã có mã. Cần xác nhận chúng phù hợp với nhau về vật tư, plant, hiệu lực, cỡ lô, đơn vị và mục đích sử dụng. Khi liên kết đúng, kế hoạch có thể tạo nhu cầu thành phần và nguồn lực; thực hiện có thể ghi nhận tiêu hao, hoạt động và thành phẩm; tài chính cùng kiểm soát chi phí có căn cứ đối chiếu giá trị.

Bài học dùng bối cảnh sản xuất rời rạc trên SAP S/4HANA với ví dụ giản lược. Các mã, công thức và giá trong bài là giả định học tập. Không áp nguyên mô hình routing này cho mọi ngành hoặc mọi hình thức sản xuất; môi trường dùng master recipe, process order, sản xuất lặp lại hoặc các giải pháp chuyên biệt cần dữ liệu và quy tắc tương ứng.

## 1. Bốn câu hỏi, bốn đối tượng

| Đối tượng | Câu hỏi chính | Nội dung trọng yếu |
|---|---|---|
| BOM — Bill of Materials | Cần những thành phần nào và bao nhiêu? | Vật tư đầu, thành phần, lượng cơ sở, lượng thành phần, đơn vị, usage, alternative và hiệu lực |
| Routing | Thực hiện công đoạn nào theo trình tự nào? | Công đoạn, work center, control key, lượng cơ sở, standard values, thời gian và phân bổ thành phần |
| Work center | Công việc diễn ra trên nguồn lực nào? | Phạm vi plant, năng lực, lịch, công thức, dữ liệu mặc định và liên kết chi phí |
| Production version | Dùng tổ hợp BOM và quy trình nào cho lần sản xuất này? | Vật tư/plant, BOM alternative, task list, hiệu lực, cỡ lô và trạng thái |

Một BOM có đủ thành phần chưa cho biết năng lực máy. Một routing có thời gian chưa cho biết chi phí nếu thiếu công thức, đơn vị hoặc giá hoạt động. Có cả BOM và routing vẫn cần cách lựa chọn tổ hợp phù hợp.

Production version liên kết một BOM alternative với routing hoặc loại task list/master recipe phù hợp, kèm điều kiện hiệu lực và cỡ lô. Cần kiểm tra vai trò và yêu cầu sử dụng theo đúng loại hình cùng phạm vi triển khai. [Nguồn: SAP Learning — lựa chọn master data và production version](https://learning.sap.com/courses/manage-production-orders-in-sap-s-4hana-manufacturing/analyzing-master-data-selection).

## 2. Chốt phạm vi triển khai trước khi duy trì dữ liệu

Một yêu cầu “tạo đủ BOM, routing và version” chưa đủ để xác định bộ dữ liệu.

| Phạm vi cần chốt | Ví dụ quyết định |
|---|---|
| Sản phẩm/edition/phiên bản | Môi trường S/4HANA nào và ứng dụng được dùng |
| Loại hình sản xuất | Rời rạc, theo quy trình, lặp lại hoặc loại hình khác |
| Plant và đối tượng | Thành phẩm/bán thành phẩm nào sản xuất tại plant nào |
| Mục đích sử dụng | Kế hoạch, thực hiện, costing hoặc kết hợp |
| Nguồn lựa chọn | Hệ thống tự chọn theo quy tắc nào, người dùng được chọn gì |
| Trạng thái và hiệu lực | Ngày, cỡ lô và trạng thái cho phép dùng |
| Thực hiện và tích hợp | Xác nhận ở ERP hay MES, có backflush hoặc ghi nhận tự động không |
| Chi phí | Giá vật tư, activity type, rate, overhead và cách định giá đầu ra |

Không giả định mọi quy trình đều dùng cùng ứng dụng hoặc cùng quy tắc chọn version. Cũng không coi sự hiện diện của một app là bằng chứng các đối tượng đã có đủ dữ liệu để sản xuất.

Ví dụ, một thiết kế chỉ dùng BOM cho mục đích kỹ thuật khác với BOM đã được chuẩn bị để lập nhu cầu, cấp phát và costing. Cần xác nhận usage, trạng thái và các điều kiện lựa chọn của chính quy trình.

## 3. BOM: đọc lượng trong quan hệ với lượng cơ sở

BOM mô tả cấu trúc thành phần. Một dòng thành phần có ý nghĩa khi đi kèm lượng cơ sở của BOM, đơn vị và các quy tắc tính lượng.

Ví dụ:

```text
Vật tư đầu: FG01.
Lượng cơ sở BOM: 100 chiếc FG01.
RM01: 200 chiếc.
PK01: 100 bộ.
```

Với giả định các thành phần biến đổi tuyến tính, không hao hụt, không lượng cố định và không quy tắc đặc biệt:

```text
Lượng thành phần = Lượng BOM cho cơ sở × Lượng cần sản xuất / Lượng cơ sở.

Cho 50 FG01:
RM01 = 200 × 50 / 100 = 100 chiếc.
PK01 = 100 × 50 / 100 = 50 bộ.
```

Không đọc 200 chiếc RM01 như lượng cần cho một FG01 nếu lượng cơ sở là 100 FG01.

### 3.1. Những trường và điều kiện cần kiểm tra

- Vật tư đầu, plant, BOM usage và alternative.
- Lượng cơ sở, đơn vị đầu ra và đơn vị từng thành phần.
- Loại dòng và việc thành phần có liên quan đến kế hoạch, thực hiện hoặc costing theo thiết kế.
- Hiệu lực, trạng thái và các thay đổi kỹ thuật áp dụng.
- Quy tắc hao hụt, lượng cố định, thành phần thay thế hoặc cấu trúc nhiều cấp nếu có.
- Dữ liệu vật tư thành phần, phạm vi sử dụng và quy đổi đơn vị.

Không tự thêm một tỷ lệ hao hụt vào ví dụ tuyến tính. Nếu có hao hụt, phải xác định loại hao hụt và công thức hệ thống áp dụng; các loại hao hụt khác nhau không luôn có thể cộng hoặc nhân giống nhau.

### 3.2. Alternative không tự nói phương án nào tốt nhất

Hai BOM alternative có thể dùng nguyên liệu hoặc công nghệ khác. Số alternative không phải thứ hạng chất lượng hoặc thứ tự tối ưu kinh tế. Cần quy tắc lựa chọn, hiệu lực và các điều kiện nghiệp vụ để biết phương án nào được dùng.

Nếu cả hai hợp lệ cùng thời điểm và cỡ lô, cần xác nhận cách chọn. Không suy hệ thống luôn chọn alternative có số nhỏ nhất hoặc rẻ nhất.

## 4. Routing: chuyển phương pháp sản xuất thành công đoạn

Routing mô tả các công đoạn và dữ liệu để lập lịch, tính nhu cầu năng lực, costing cùng thực hiện theo thiết kế.

| Nội dung | Cần hiểu |
|---|---|
| Task list type/group/counter | Định danh đúng quy trình, không chỉ mô tả |
| Vật tư/plant được gán | Quy trình này dùng cho đối tượng nào |
| Usage, status, validity, lot-size range | Điều kiện được phép lựa chọn |
| Sequence và operation | Trình tự chính, nhánh hoặc công đoạn thay thế nếu có |
| Work center | Nguồn lực thực hiện công đoạn |
| Control key | Những chức năng nào của công đoạn được thực hiện theo cấu hình |
| Base quantity và standard values | Căn cứ tính thời gian, hoạt động và nhu cầu |
| Component allocation | Thành phần được gắn với công đoạn nào |

Không suy một standard value luôn tính theo giờ hoặc theo từng sản phẩm. Nó có đơn vị, lượng cơ sở và công thức liên quan.

### 4.1. Phân biệt setup và processing

Một mô hình đơn giản có:

```text
Setup cố định cho một lệnh = 60 phút.
Processing = 300 phút cho 100 sản phẩm.

Thời gian nguồn lực cho Q sản phẩm:
T = 60 + 300 × Q / 100.
```

Với Q = 100, T = 360 phút. Với Q = 50, T = 210 phút, không phải 180 phút, vì setup vẫn là 60 phút.

Công thức này là giả định của bài. Trong hệ thống cần kiểm tra công thức nào dùng cho scheduling, capacity và costing; không mặc định một công thức có tên “thời gian” quyết định cả ba theo cùng cách.

### 4.2. Thành phần cần ở công đoạn nào?

BOM cho biết tổng nhu cầu; component allocation giúp xác định thành phần liên quan công đoạn nào theo quy trình. Điều này có thể ảnh hưởng thời điểm cần vật tư, cấp phát, backflush và khả năng quan sát thực hiện.

Không đánh dấu phân bổ đúng chỉ vì mọi thành phần hiện trong lệnh. Cần kiểm tra chúng gắn đúng công đoạn nếu thiết kế yêu cầu. Nếu công cụ áp một mặc định khi chưa phân bổ, xác nhận mặc định đó có đáp ứng nghiệp vụ không.

## 5. Work center: nguồn lực, năng lực và chi phí

Work center có thể đại diện máy, nhóm máy, dây chuyền hoặc nhóm nhân sự. SAP mô tả dữ liệu work center phục vụ scheduling, costing, capacity planning và giá trị mặc định của công đoạn; đối tượng được tạo theo plant và có các phần như capacity, scheduling, assignment và costing. [Nguồn: SAP Help — Work Center](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/d74941cf210b44768dc074ce2f243890/d184b8535c39b44ce10000000a174cb4.html).

### 5.1. Năng lực có sẵn và nhu cầu là hai phía

Một work center có thể có lịch và thời gian làm việc tạo năng lực khả dụng. Routing cùng công thức tạo nhu cầu năng lực cho lệnh.

Ví dụ giản lược: một nguồn lực có 480 phút khả dụng trong ngày; một lệnh cần 360 phút trên chính nguồn lực đó. Nếu không có tải khác, mức sử dụng danh nghĩa là:

```text
360 / 480 = 75%.
```

Số 75% chưa chứng minh lịch trình thực tế khả thi nếu còn ràng buộc thứ tự, ca, thời điểm vật tư, nguồn lực phụ hoặc các lệnh khác. Cũng không chứng minh hệ thống tự chặn quá tải; kiểm tra chế độ lập lịch và phạm vi kiểm soát thực tế.

### 5.2. Nối sang kiểm soát chi phí

Dữ liệu costing của work center có thể nối đến cost center, activity type và công thức tính lượng hoạt động theo hiệu lực. Giá hoạt động còn phải có ở nguồn dữ liệu giá phù hợp kỳ/phiên bản của phép tính.

```text
Standard values công đoạn
→ công thức tính lượng hoạt động
→ activity type và cost center theo thiết kế
→ rate phù hợp kỳ/phiên bản
→ chi phí hoạt động được tính.
```

Tên work center không phải tài khoản hoặc trung tâm chi phí. Hai work center có thể có quan hệ tổ chức khác nhau; không tự gộp chúng khi đối chiếu giá thành.

### 5.3. Đơn vị thời gian và đơn vị giá

Nếu routing dùng phút nhưng rate là VND/giờ, cần quy đổi:

```text
360 phút = 6 giờ.
6 giờ × 120.000 VND/giờ = 720.000 VND.
```

Lấy 360 nhân trực tiếp 120.000 sẽ làm chi phí tăng 60 lần. Nếu rate được niêm yết cho nhiều đơn vị hoạt động, phải xét thêm price unit hoặc quy tắc tương ứng của nguồn giá.

## 6. Production version: liên kết có điều kiện

Một production version cần chỉ rõ:

- Vật tư và plant.
- BOM usage/alternative được chọn.
- Task list type, group và counter hoặc đối tượng quy trình tương ứng.
- Ngày bắt đầu/kết thúc có hiệu lực.
- Cỡ lô từ/đến cùng đơn vị.
- Trạng thái, khóa sử dụng và kết quả kiểm tra liên quan.

Không chỉ điền mã BOM/routing mà bỏ thời gian và lượng. BOM cùng routing cần phù hợp với toàn bộ phạm vi mà version công bố, không chỉ một ngày kiểm tra thuận tiện.

SAP mô tả consistency check xem xét các đối tượng được gán, hiệu lực và khoảng cỡ lô. Vì vậy, phải đọc thông báo chi tiết khi có cảnh báo/lỗi thay vì chỉ chụp màu trạng thái. [Nguồn: SAP Help — Consistency Checks for Production Versions](https://help.sap.com/docs/SAP_ERP/0ceda61afeae4ec5a3bb021661b342e7/b78abf53f106b44ce10000000a174cb4.html).

### 6.1. Phạm vi bao phủ phải nhất quán

Giả sử version cho phép 1–500 chiếc nhưng routing chỉ phù hợp 1–100 chiếc. Một lệnh 50 chiếc có thể chưa bộc lộ vấn đề, nhưng dữ liệu công bố không nhất quán cho lượng 200 chiếc.

Tương tự, version có hiệu lực đến cuối năm trong khi BOM chỉ hợp lệ đến cuối tháng không chứng minh được phương án sử dụng xuyên năm.

### 6.2. Đèn xanh không xác nhận mọi yêu cầu

Consistency check có thể xác nhận quan hệ cấu trúc theo các điều kiện công cụ kiểm. Nó không thay người dùng xác nhận tỷ lệ vật tư, năng lực thực tế, mức giá hoặc chất lượng phương pháp sản xuất.

Một BOM dùng 3 linh kiện thay vì 2 vẫn có thể tồn tại hợp lệ về cấu trúc. Muốn phát hiện sai nghiệp vụ, cần dữ liệu kỳ vọng và kiểm thử.

Kết quả kiểm tra âm cũng không nên được diễn giải như mọi cách sử dụng tự bị khóa. Cần kiểm tra cơ chế chọn/khóa và hành vi ở đúng quy trình thực tế.

## 7. Bộ dữ liệu minh họa: hai phương án sản xuất FG01

### 7.1. Phạm vi và giả định

Plant P100 thuộc C100; FG01 quản lý theo chiếc, sản xuất nội bộ. Có hai phương án cho cùng đầu ra, không có khác biệt chất lượng trong mô hình học tập.

| Vật tư thành phần | Đơn vị | Giá định giá giả định |
|---|---|---:|
| RM-A | Chiếc | 10.000 VND/chiếc |
| RM-B | Chiếc | 9.000 VND/chiếc |
| PK01 | Bộ | 5.000 VND/bộ |

Các giả định:

1. Lượng thành phần biến đổi tuyến tính theo lượng cơ sở, không hao hụt, phế phẩm, đồng sản phẩm hoặc lượng cố định.
2. Mọi vật tư và dữ liệu tổ chức hợp lệ; đủ nguyên liệu tại phạm vi cần dùng.
3. Setup thực hiện một lần cho mỗi lệnh, processing tỷ lệ theo lượng. Không chồng công đoạn, chia lệnh hoặc thực hiện song song.
4. Mỗi phương án dùng một nguồn lực cho cả setup và processing; toàn bộ thời gian được tính vào một lượng hoạt động theo rate của bài.
5. Không overhead, thuê ngoài, thuế, ngoại tệ hoặc chi phí bổ sung. Không làm tròn giữa các bước ngoài mức cần hiển thị.
6. Dữ liệu có hiệu lực từ ngày D1 đến D2 do lớp học cấp. Các kiểm thử chính dùng ngày D nằm trong khoảng đó.
7. Phương án lựa chọn trong bài phải được kiểm chứng theo cấu hình; không giả định hệ thống tự chọn giá thành thấp nhất.

### 7.2. BOM và routing

| Nội dung | Phương án 01 | Phương án 02 |
|---|---|---|
| BOM alternative | 01 | 02 |
| Lượng cơ sở | 100 FG01 | 100 FG01 |
| Nguyên liệu chính | 200 RM-A | 200 RM-B |
| Bao bì | 100 PK01 | 100 PK01 |
| Routing | RT01, đúng group/counter được cấp | RT02, đúng group/counter được cấp |
| Công đoạn | 0010 | 0010 |
| Work center | WC01 | WC02 |
| Setup cố định/lệnh | 60 phút | 120 phút |
| Processing cho 100 FG01 | 300 phút | 100 phút |
| Rate hoạt động | 120.000 VND/giờ | 180.000 VND/giờ |

Các thành phần được phân bổ cho công đoạn 0010 theo thiết kế bài. RT01/RT02 là nhãn minh họa; khi làm thực tế giữ định danh task list đầy đủ.

### 7.3. Production version

| Version | BOM/routing | Cỡ lô nguyên chiếc | Hiệu lực |
|---|---|---:|---|
| PV01 | Alternative 01 + RT01 | 1–100 | D1–D2 |
| PV02 | Alternative 02 + RT02 | 101–1.000 | D1–D2 |

BOM và routing liên quan phải bao phủ khoảng lượng/ngày mà version công bố. Vì lượng chỉ là số nguyên chiếc trong bài, ranh giới 100/101 không tạo khoảng trống. Nếu cho phép lượng lẻ, cần thiết kế lại khoảng hoặc quy tắc lựa chọn và kiểm thử đúng điểm giữa.

## 8. Thiết lập theo thứ tự có phụ thuộc

### Bước 1 — Xác nhận material master và tổ chức

Kiểm tra FG01, RM-A, RM-B, PK01 có đúng đơn vị, dữ liệu plant, định giá và khả năng sử dụng. FG01 có dữ liệu kế hoạch/thực hiện phù hợp sản xuất nội bộ.

### Bước 2 — Tạo/kiểm tra work center

Duy trì WC01/WC02 trong P100, lịch, năng lực, đơn vị thời gian, công thức và liên kết costing theo bài. Kiểm tra hiệu lực của cost center/activity type và rate liên quan.

Không sao chép một work center rồi giữ nguyên cost center hoặc công thức ngoài phạm vi chỉ vì không có lỗi lưu.

### Bước 3 — Tạo/kiểm tra BOM alternative

Duy trì đúng vật tư đầu/plant, usage, alternative, lượng cơ sở và thành phần. Nổ BOM cho một lượng cụ thể để xác nhận đơn vị và phép nhân, thay vì chỉ nhìn danh sách dòng.

### Bước 4 — Tạo/kiểm tra routing

Duy trì đúng group/counter, công đoạn, work center, base quantity, standard values và control key. Gán thành phần đúng công đoạn. Xác nhận usage/status/hiệu lực/cỡ lô cho mục đích áp dụng.

### Bước 5 — Tạo/kiểm tra production version

Gắn đúng các định danh, ngày và lượng; chạy consistency check, đọc chi tiết và lưu kết quả theo cơ chế công cụ.

### Bước 6 — Kiểm thử lựa chọn thực tế

Tạo đối tượng kế hoạch/lệnh theo phạm vi đào tạo, quan sát version, BOM và routing được chọn. Kiểm tra thành phần, công đoạn, thời gian và planned cost trong đối tượng kết quả.

Tên app hoặc mã giao dịch cụ thể do tài liệu đúng môi trường xác nhận. Không lấy một ứng dụng có tên tương tự nhưng thuộc giải pháp sản xuất khác làm bằng chứng cách duy trì trong mọi hệ thống.

## 9. Tính kỳ vọng cho lệnh 100 FG01 dùng PV01

### 9.1. Lượng và chi phí vật tư

```text
RM-A = 200 × 100 / 100 = 200 chiếc.
PK01 = 100 × 100 / 100 = 100 bộ.

Chi phí RM-A = 200 × 10.000 = 2.000.000 VND.
Chi phí PK01 = 100 × 5.000 = 500.000 VND.
Tổng vật tư = 2.500.000 VND.
```

Không lấy RM-B của alternative 02 vào phép tính PV01. Cùng vật tư đầu FG01 không có nghĩa cộng cả hai BOM như hai cấp cấu trúc liên tiếp.

### 9.2. Thời gian, năng lực và hoạt động

```text
Setup = 60 phút.
Processing = 300 × 100 / 100 = 300 phút.
Tổng = 360 phút = 6 giờ.

Chi phí hoạt động = 6 × 120.000 = 720.000 VND.
```

Nếu WC01 có 480 phút khả dụng trong ngày, không có lệnh khác và mọi ràng buộc bổ sung được bỏ qua theo bài, nhu cầu danh nghĩa bằng 75% năng lực ngày.

### 9.3. Tổng chi phí kế hoạch

```text
Tổng = 2.500.000 + 720.000 = 3.220.000 VND.
Chi phí quy đổi/FG01 = 3.220.000 / 100 = 32.200 VND/chiếc.
```

Đây là phép tính dự kiến trong mô hình đã định nghĩa. Trên hệ thống cần xác nhận costing dùng đúng giá, ngày, công thức và phạm vi chi phí. Không đặt giá chuẩn bằng con số này nếu chưa thực hiện quy trình costing/giá được phép.

### 9.4. Nối sang thực hiện và giá trị

Nếu bài mở rộng sang thực hiện và giả định giá chuẩn FG01 đã được thiết lập hợp lệ là 32.200 VND/chiếc, thực tế đúng kế hoạch, không WIP cuối, overhead hay chênh lệch:

| Sự kiện | Tác động giá trị theo chức năng |
|---|---|
| Xuất 200 RM-A và 100 PK01 cho lệnh | Giảm tồn nguyên liệu/bao bì 2.500.000; ghi nhận chi phí vật tư trên lệnh |
| Xác nhận lượng hoạt động 6 giờ đúng rate | Chi phí hoạt động trên lệnh 720.000; đối ứng theo cơ chế phân bổ hoạt động được thiết kế |
| Nhập 100 FG01 | Tăng tồn thành phẩm 3.220.000; ghi Có đối tượng/lệnh theo cơ chế định giá đầu ra |

Bảng mô tả quan hệ giá trị, không yêu cầu tự ghi bút toán trực tiếp. Chi phí hoạt động không tự là khoản phải trả nhà cung cấp mới. Số hiệu tài khoản, activity type và dòng kế toán cần lấy theo thiết kế.

Tổng chi phí ghi Nợ lệnh và giá trị ghi Có từ đầu ra bằng nhau trong mô hình này. Điều đó không tự có nghĩa mọi trạng thái lệnh hoặc bước quyết toán đã hoàn tất; vẫn phải kiểm tra quy trình cuối kỳ và trạng thái trong phạm vi được giao.

## 10. Kiểm phương án lớn bằng một ca độc lập

Dùng lệnh mới 200 FG01 tại ngày D, độc lập với lệnh 100. Trong bảng cỡ lô của bài, PV02 là phương án đủ điều kiện.

```text
RM-B = 200 × 200 / 100 = 400 chiếc.
PK01 = 100 × 200 / 100 = 200 bộ.
Chi phí vật tư = 400 × 9.000 + 200 × 5.000
               = 3.600.000 + 1.000.000
               = 4.600.000 VND.

Setup = 120 phút.
Processing = 100 × 200 / 100 = 200 phút.
Tổng = 320 phút.
Chi phí hoạt động = 320 / 60 × 180.000 = 960.000 VND.

Tổng chi phí mô hình = 5.560.000 VND.
Chi phí quy đổi = 27.800 VND/chiếc.
```

Không đem 27.800 VND so với 32.200 VND rồi kết luận toàn bộ chênh lệch do work center. Hai ca còn khác nguyên liệu và cỡ lô. Muốn phân tích riêng tác động nguồn lực, cần giữ các yếu tố khác tương đương.

Nếu FG01 vẫn có giá chuẩn 32.200 VND và lệnh 200 thực hiện đúng chi phí mô hình 5.560.000 VND, giá trị nhập chuẩn sẽ là 6.440.000 VND. Chênh lệch 880.000 VND cần được phân tích/xử lý theo thiết kế; không tự đổi giá chuẩn riêng cho từng lệnh để ép cân bằng. Ca phần này chỉ yêu cầu kiểm kế hoạch và lựa chọn dữ liệu, không khẳng định đã xử lý xong chênh lệch thực tế.

## 11. Bộ kiểm thử hiệu lực, cỡ lô và liên kết

Các ca cần dữ liệu riêng hoặc chỉ dừng ở mức kế hoạch/kiểm tra theo phạm vi bài.

| Ca | Điều kiện | Kỳ vọng theo bộ dữ liệu |
|---|---|---|
| T01 | Ngày D, lượng 100 | PV01 đủ điều kiện, thành phần RM-A/PK01, routing RT01 |
| T02 | Ngày D, lượng 101 | PV02 đủ điều kiện theo ranh giới lượng nguyên |
| T03 | Ngày D, lượng 200 | PV02, RM-B 400 chiếc, PK01 200 bộ, 320 phút |
| T04 | Lượng trên 1.000 | Không có version đủ điều kiện trong bộ đã chuẩn bị; phản ứng theo quy tắc chọn thực tế |
| T05 | Ngày trước D1 hoặc sau D2 | Không dùng các version ngoài hiệu lực; không âm thầm chọn dữ liệu không hợp lệ |
| T06 | Version trỏ sai routing/counter | Consistency và/hoặc bước chọn dữ liệu bộc lộ sai lệch phù hợp |
| T07 | Thiếu rate, dữ liệu còn lại đủ | Phát hiện thiếu căn cứ costing; không coi chi phí bằng không là đúng |
| T08 | Sai đơn vị phút/giờ | Kết quả lệch khỏi kỳ vọng 720.000 hoặc 960.000 được phát hiện |
| T09 | Hai version chồng phạm vi | Xác nhận quy tắc lựa chọn; không mặc định rẻ nhất hoặc mã nhỏ nhất |
| T10 | Đổi BOM/routing sau khi đã tạo lệnh | Xác định lệnh đang giữ dữ liệu nào và cơ chế đọc lại; không giả định tự cập nhật |

Một ca lỗi do thiếu quyền không chứng minh kiểm soát cỡ lô. Một cảnh báo tính nhất quán cũng không tự chứng minh lệnh đã bị chặn. Kết luận cần chỉ đúng điều kiện và nơi hệ thống kiểm tra.

## 12. Dữ liệu chủ và dữ liệu trong lệnh có thể khác thời điểm

Khi tạo lệnh, hệ thống lựa chọn và đưa dữ liệu cần thiết vào đối tượng giao dịch theo thiết kế. Sau đó, thay dữ liệu chủ không luôn có nghĩa mọi lệnh đang mở đã được cập nhật.

Khi điều tra “BOM hiện tại đúng nhưng lệnh vẫn sai”, kiểm tra:

1. Lệnh được tạo ngày nào và dùng ngày lựa chọn dữ liệu nào.
2. Version, alternative, routing và counter thực tế được dùng.
3. Lệnh giữ các thành phần/công đoạn nào sau khi tạo.
4. Có thay đổi tay hoặc đọc lại master data không.
5. Đã có cấp phát, xác nhận, nhập thành phẩm hoặc bút toán chưa.

Nếu cần đọc lại dữ liệu, đánh giá tác động đến reservations, công đoạn, lịch, planned cost và phần đã thực hiện. Không dùng nút đọc lại như thao tác vô hại cho mọi trạng thái lệnh.

Thay đổi BOM hoặc routing có hiệu lực trong tương lai cũng cần kiểm thử đúng ngày. Dùng ngày hôm nay để kiểm một thay đổi tương lai có thể cho kết quả đúng của hiện tại nhưng chưa kiểm được yêu cầu.

## 13. Chẩn đoán theo kết quả sai

| Hiện tượng | Các điểm nên kiểm tra |
|---|---|
| Lượng linh kiện gấp 100 lần | Lượng cơ sở BOM, đơn vị, tỷ lệ và công thức lượng |
| Lệnh dùng sai nguyên liệu | Version, BOM usage/alternative, hiệu lực và thay đổi trong lệnh |
| Thiếu thành phần tại công đoạn cần dùng | Component allocation, dữ liệu được đưa vào lệnh và quy tắc mặc định |
| Không chọn được routing | Vật tư/plant gán, status, usage, hiệu lực, cỡ lô, type/group/counter |
| Nhu cầu năng lực bằng không hoặc sai | Control key, standard values, công thức và capacity category |
| Chi phí hoạt động bằng không | Cost center/activity type, hiệu lực, rate, công thức và đơn vị |
| Chi phí tăng 60 lần | Phút/giờ hoặc đơn vị hoạt động và căn cứ giá |
| Ngày hoàn tất không hợp lý | Lịch/ca, công thức duration, queue/wait/move nếu áp dụng và các ràng buộc |
| Đèn kiểm tra xanh nhưng kế hoạch sai | Nội dung nghiệp vụ có thể sai dù liên kết cấu trúc hợp lệ |
| Sửa dữ liệu chủ mà lệnh không đổi | Thời điểm sao chép, hiệu lực và cơ chế cập nhật lệnh |

Đi từ đối tượng lệnh/kế hoạch thực tế về dữ liệu nguồn. Không chỉ mở một BOM có tên giống rồi kết luận hệ thống đã dùng nó.

## 14. Trách nhiệm và phạm vi thay đổi

Người quản lý cấu trúc kỹ thuật xác nhận thành phần và quy trình; sản xuất xác nhận cách thực hiện; kế hoạch xác nhận cỡ lô, hiệu lực cùng nguồn lực; kiểm soát chi phí xác nhận công thức, rate và căn cứ giá trị. Functional nối các quyết định thành dữ liệu nhất quán và tiêu chí kiểm thử.

Trước thay đổi, ghi rõ:

```text
Đối tượng và khóa đầy đủ:
Plant/vật tư/phương án liên quan:
Ý nghĩa trước/sau:
Ngày và cỡ lô bị ảnh hưởng:
Lệnh/kế hoạch đang mở:
Ảnh hưởng lượng, thời gian, năng lực và chi phí:
Quyết định cập nhật dữ liệu đang dùng:
Ca kiểm thử cùng bằng chứng:
```

Nếu có MES hoặc hệ thống kỹ thuật nhận dữ liệu, phải kiểm tra phiên bản thông điệp, định danh công đoạn và hiệu lực đồng bộ. Dữ liệu ERP đã đổi không tự chứng minh hướng dẫn tại xưởng hoặc dữ liệu thực thi bên ngoài đã đổi theo.

## 15. Bài tập tự đối chiếu

Dùng một bộ dữ liệu độc lập:

- FG02 tại P200, lệnh 50 chiếc.
- BOM cơ sở 100 FG02: 300 RM02 và 100 PK02.
- RM02 giá 8.000 VND/chiếc; PK02 giá 2.000 VND/bộ.
- Routing có một công đoạn: setup 30 phút/lệnh, processing 200 phút/100 FG02.
- Work center có một hoạt động cho cả hai loại thời gian, rate 90.000 VND/giờ.
- Version PV10 liên kết đúng BOM/routing, cỡ lô 1–100 chiếc, hiệu lực D1–D2; ngày lệnh nằm trong hiệu lực.
- Không hao hụt, overhead, chi phí hoặc quy tắc đặc biệt khác.

Trả lời trước khi xem đối chiếu:

1. Nhu cầu RM02 và PK02 là bao nhiêu?
2. Thời gian và chi phí hoạt động là bao nhiêu?
3. Tổng chi phí mô hình và chi phí quy đổi trên một FG02 là bao nhiêu?
4. Có thể dùng PV10 cho lệnh 150 chiếc chỉ vì BOM tồn tại không?
5. Đèn consistency xanh có chứng minh giá RM02 đúng không?

### Tự đối chiếu

```text
RM02 = 300 × 50 / 100 = 150 chiếc.
PK02 = 100 × 50 / 100 = 50 bộ.
Chi phí vật tư = 150 × 8.000 + 50 × 2.000 = 1.300.000 VND.

Processing = 200 × 50 / 100 = 100 phút.
Tổng thời gian = 30 + 100 = 130 phút.
Chi phí hoạt động = 130 / 60 × 90.000 = 195.000 VND.

Tổng chi phí = 1.300.000 + 195.000 = 1.495.000 VND.
Chi phí quy đổi = 1.495.000 / 50 = 29.900 VND/FG02.
```

PV10 không bao phủ 150 chiếc theo bảng dữ liệu, nên cần phương án/version hợp lệ cho lượng đó hoặc quyết định thiết kế phù hợp; không tự kéo rộng cỡ lô để vượt kiểm tra.

Consistency xanh không xác nhận tính đúng nghiệp vụ của giá RM02. Giá cần nguồn, thời điểm và phép đối chiếu riêng trong costing.

## 16. Tiêu chí đủ dữ liệu để chuyển sang thực hành sản xuất

Bộ dữ liệu đủ dùng khi có thể chọn đúng tổ hợp cho một vật tư/plant/ngày/lượng cụ thể, giải thích được thành phần, công đoạn, nguồn lực và chi phí dự kiến. Kết quả phải được quan sát trong đối tượng kế hoạch hoặc lệnh thực tế, không chỉ tồn tại trong bốn màn hình dữ liệu chủ.

Khi mở rộng đến thực hiện, cần đối chiếu thêm tiêu hao, hoạt động, thành phẩm và chi phí đã ghi nhận. Mối nối này giúp functional xác định sai lệch nằm ở cấu trúc, lựa chọn dữ liệu, quy tắc tính hay sự kiện thực hiện, đồng thời giữ được quan hệ giữa sản xuất, logistics, tài chính và kiểm soát chi phí.