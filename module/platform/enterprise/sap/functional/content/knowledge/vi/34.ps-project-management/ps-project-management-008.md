# Kiểm chứng nghiệm thu milestone, billing và thay đổi phạm vi hoặc vượt ngân sách theo hợp đồng

## 1. Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, kiểm thử một dự án khách hàng phải nối được điều khoản hợp đồng, WBS, xác nhận thực hiện, nghiệm thu, hóa đơn và sổ kế toán. Bài này thuộc chương **Quản lý dự án SAP PS**, tập trung vào ba câu hỏi:

1. Mốc nào thực sự đủ điều kiện nghiệm thu và được phép đưa vào billing?
2. Vì sao số giờ thực làm, doanh thu, hóa đơn và tiền thu có thể khác nhau mà vẫn đúng?
3. Một đề nghị phát sinh hoặc đơn mua bổ sung phải qua những kiểm soát nào trước khi làm thay đổi giá trị hợp đồng hay ngân sách?

Sau bài học, người học có thể lập ma trận điều kiện, thiết kế phép thử thuận/nghịch, đối chiếu kết quả theo kỳ và nhận diện điểm cần cấu hình giữa PS, SD, CO, MM và FI. Bài dùng dữ liệu giả lập **DV-07 · Dự án dịch vụ qua hai kỳ**; không hướng dẫn thực hiện giao dịch trên hệ thống sản xuất.

### Lưu ý về giải pháp SAP

Phần cơ chế milestone bên dưới lấy PS tích hợp SD trong SAP S/4HANA làm mô hình tham chiếu. SAP ERP, S/4HANA on-premise và các giải pháp dự án trên Cloud không có cùng toàn bộ màn hình, phạm vi hay cách cấu hình. Trước khi thực hành, ghi rõ sản phẩm, phiên bản và chức năng đã kích hoạt; không ghép hướng dẫn của nhiều giải pháp thành một luồng giả định.

Theo tài liệu SAP Learning, milestone billing cần WBS có billing element, sales order item gán cho billing element, milestone tích hợp SD và billing plan liên kết milestone ở sales order item. Ngày thực tế của milestone có thể gỡ khóa billing của dòng kế hoạch tương ứng. Đây là quan hệ kỹ thuật cần kiểm chứng, không phải bằng chứng thay thế chữ ký khách hàng. [SAP Learning: Billing Projects with Milestone Billing](https://learning.sap.com/courses/exploring-logistics-projects-in-sap-s-4hana/billing-projects-with-milestone-billing-1).

## 2. Tách những sự kiện thường bị đánh đồng

| Sự kiện | Câu hỏi phải trả lời | Bằng chứng trong bài |
|---|---|---|
| Hoàn thành công việc | Đã làm bao nhiêu giờ, cho WBS nào? | Bảng giờ thực làm |
| Duyệt giờ | Giờ có đúng hồ sơ, được người có thẩm quyền duyệt không? | Trạng thái từng dòng giờ |
| Nghiệm thu | Khách chấp nhận phần việc nào, vào ngày nào? | AC-06 hoặc AC-07 |
| Hoàn thành milestone kỹ thuật | Hệ thống ghi ngày thực tế và trạng thái gì? | Dữ liệu milestone và nhật ký thay đổi |
| Đủ điều kiện billing | Dòng nào đến hạn, hết khóa và chưa lập hóa đơn? | Billing plan, căn cứ tính phí, luồng chứng từ |
| Ghi nhận doanh thu | Sự kiện nào tạo doanh thu của kỳ? | Quy ước ghi nhận và bút toán |
| Lập hóa đơn | Khách đã bị lập phải thu bao nhiêu? | INV-10, INV-20, CM-07 và chứng từ FI |
| Thu tiền | Đã nhận tiền và phân bổ cho hóa đơn nào? | PAY-07, khoản mở còn lại |

**Quy ước riêng của DV-07:** doanh thu phát sinh khi khách nghiệm thu; hóa đơn có thể lập sau. Chi phí thuộc tháng phát sinh, không vốn hóa. Đây là giả định học tập để thử báo cáo, không phải kết luận rằng mọi dự án SAP đều ghi nhận theo phương pháp này.

Một milestone được xác nhận nội bộ quá sớm có thể làm mất khóa kỹ thuật, nhưng không làm hợp lệ một hóa đơn thiếu nghiệm thu. Vì thế phải kiểm tra cả cơ chế hệ thống lẫn hồ sơ nghiệp vụ. Nếu cần hai tầng kiểm soát, thiết kế trạng thái/phê duyệt và phân quyền phù hợp, rồi thử khả năng đi vòng. Không mặc định hệ thống tiêu chuẩn tự hiểu điều khoản hợp đồng viết bằng văn bản.

## 3. Đề thực hành DV-07

### 3.1. Hợp đồng và dữ liệu nền

- **HD-07**, khách hàng **KH-07**, tiền tệ VND, bỏ qua thuế.
- Dự án **PS-07** gồm **WBS-10: tư vấn** và **WBS-20: triển khai**.
- Báo giá **BG-07** dự kiến 20 giờ. Giá bán 1.000.000 đồng/giờ; chỉ giờ được duyệt và khách nghiệm thu mới được tính phí.
- Chi phí nội bộ 400.000 đồng/giờ thực làm, kể cả giờ chưa được chấp nhận về hồ sơ. Chi hộ được khách duyệt thu lại đúng giá.
- WBS-20 chỉ được nghiệm thu sau WBS-10.
- Đề nghị thêm **2 giờ chưa được duyệt** không nằm trong bảng giờ.
- Trong bản sao lập kế hoạch, ngày 26/06/2026 NV-07 có 8 giờ trống nhưng được xếp 8 giờ cho PS-07 và 3 giờ cho PS-08. Phải đổi lịch hoặc đổi người cho 3 giờ trùng trước khi chốt.
- Chốt tháng và mọi thời điểm đối chiếu theo giờ Việt Nam.

Không sửa số giờ thực làm của PS-07 để che quá tải nguồn lực. Bản sao kế hoạch dùng để tìm và giải quyết xung đột; bảng giờ là bằng chứng thực hiện riêng.

### 3.2. Chuỗi sự kiện cần kiểm chứng

| Ngày năm 2026 | Chứng từ | Nội dung |
|---|---|---|
| 25/06 | TS-10 | WBS-10 làm 12 giờ, duyệt đủ 12 giờ |
| 26/06 | TS-20 | WBS-20 làm 8 giờ; duyệt 5 giờ, trả về 3 giờ vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10: 600.000 được thu lại; chi phí WBS-20: 400.000 tự chịu |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20, không thêm giờ hoặc chi phí |
| 05/07 | AC-07, INV-20 | Nghiệm thu và lập hóa đơn 8 giờ WBS-20 |
| 08/07 | PAY-07 | Thu 18.600.000: hết INV-10 và 6.000.000 của INV-20; phần còn lại tranh chấp |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20; phần chưa trả sau giảm vẫn là phải thu |

Tranh chấp giá không tự động đảo nghiệm thu. Trong bài, chỉ giảm doanh thu khi hai bên ký giảm giá ngày 12/07.

### 3.3. Nhiệm vụ người học

Trước khi xem phần tự đối chiếu:

1. Lập điều kiện cho phép nghiệm thu và billing từng WBS tại ngày 30/06, 04/07 và 05/07.
2. Tính giờ thực làm, giờ được duyệt, giờ được nghiệm thu và giờ có thể tính phí ở cuối tháng 6.
3. Tính doanh thu, hóa đơn thuần, thu tiền, chi phí, lãi gộp và hai loại số dư cuối kỳ cho tháng 6, tháng 7.
4. Xác định tác động của đề nghị thêm 2 giờ, khoản tranh chấp và CM-07 lên hợp đồng, doanh thu và phải thu.
5. Đối chứng riêng tiền công **trước giảm giá** giữa trả theo giờ, trả theo hai mốc 12 và 8 triệu, và trọn gói 19 triệu. Chi hộ 600.000 luôn tính riêng.
6. Thực hiện phép thử ngân sách ở mục 7 trên bản sao độc lập, không nhập các giao dịch thử vào sổ kết quả của bài chính.

## 4. Chuyển hợp đồng thành thiết kế kiểm soát

### 4.1. Ma trận điều kiện nghiệp vụ

Các tên M-10, M-20 dưới đây là nhãn thiết kế cho hai mốc của bài, không phải chứng từ mới của bộ dữ liệu.

| Điểm kiểm soát | M-10 / WBS-10 | M-20 / WBS-20 | Trường hợp phải từ chối |
|---|---|---|---|
| Phạm vi được duyệt | Phần tư vấn của HD-07 | Phần triển khai của HD-07 | Đưa 2 giờ đề nghị thêm vào phạm vi hiện hành |
| Hồ sơ giờ | 12 giờ TS-10 được duyệt | 8 giờ TS-20 chỉ đủ duyệt từ 04/07 | Tính tiền cả 3 giờ bị trả trước khi sửa hồ sơ |
| Điều kiện trước sau | Không có điều kiện WBS khác trong đề | WBS-10 đã nghiệm thu | Nghiệm thu M-20 trước M-10 |
| Khách nghiệm thu | AC-06 ngày 30/06 | AC-07 ngày 05/07 | Dùng duyệt giờ nội bộ thay cho AC |
| Quyền tính phí | 12 giờ và 600.000 chi hộ | 8 giờ, không thu khoản tự chịu 400.000 | Cộng chi phí tự chịu thành khoản thu khách |
| Chống tính trùng | Một lần cho phạm vi AC-06 | Một lần cho phạm vi AC-07 | Dòng đã billing vẫn được chọn lại |

Điều kiện nghiệp vụ cho một dòng giờ trong mô hình này:

```text
Đủ điều kiện tính phí
= thuộc phạm vi hợp đồng được duyệt
  AND giờ được duyệt
  AND khách đã nghiệm thu dòng/phạm vi tương ứng
  AND điều kiện mốc trước đã thỏa, nếu có
  AND chưa được tính phí trước đó
```

Đây là quy tắc thiết kế của bài, không phải cú pháp cấu hình SAP. Khi triển khai phải xác định chức năng chuẩn, trạng thái người dùng, workflow hay bước kiểm tra bổ sung nào thực thi từng điều kiện. Nếu dùng kiểm tra thủ công trong mô phỏng, ghi rõ đó là kiểm soát thủ công và ai chịu trách nhiệm.

### 4.2. Những điểm cần rà soát trong cấu hình

| Nhóm cấu hình / dữ liệu | Nội dung phải xác minh | Bằng chứng mong đợi |
|---|---|---|
| Cấu trúc PS và SD | Billing element, gán WBS vào sales order item, liên kết mốc với dòng billing plan | Bảng ánh xạ WBS → item → milestone → dòng billing |
| Căn cứ tính tiền | Theo giờ, theo giá trị mốc hay trọn gói; giá, tiền tệ, chi hộ | Giá trị tính lại độc lập và điều khoản hợp đồng |
| Điều khiển ngày và khóa | Ngày kế hoạch, ngày thực tế, ngày billing; ai được xác nhận hoặc gỡ khóa | Trước/sau thay đổi, người thao tác và lý do |
| Nghiệm thu | Tài liệu, phạm vi, số lượng, ngày ký và điều kiện mốc trước | AC gắn đúng WBS và phạm vi |
| Kế toán | Phương pháp ghi nhận doanh thu, xử lý chưa lập hóa đơn, tài khoản và đối tượng CO | Luồng hạch toán không tạo doanh thu hai lần |
| Ngân sách | Đối tượng mang ngân sách, cơ sở kiểm tra, phạm vi năm/tổng, cam kết và ngưỡng phản ứng | Kết quả thử cảnh báo/chặn cùng số sử dụng |
| Điều chỉnh | Quyền phê duyệt giảm giá, tham chiếu hóa đơn và tác động FI | CM-07 truy được INV-20 và thỏa thuận giảm |

SAP cho phép ngày billing dùng ngày cố định hoặc ngày từ milestone theo quy tắc được cấu hình. Billing plan cũng có thể dùng giá trị hoặc tỷ lệ ở từng mốc. Vì vậy không suy giá trị hóa đơn chỉ từ tên milestone. [SAP Help: Billing Plan Functions](https://help.sap.com/docs/SAP_ERP/62ee292c419c41a9ab9609d73af0aa37/b46fb6535fe6b74ce10000000a174cb4.html).

**Giới hạn cần nêu trong biên bản kiểm thử:** quy tắc thứ tự WBS-10 trước WBS-20 và điều kiện chữ ký khách không được coi là đã thực thi chỉ vì đã tạo liên kết milestone. Phải có phép thử cố tình vi phạm và bằng chứng bị giữ lại. Một quan hệ lịch trong kế hoạch chưa đủ chứng minh hệ thống chặn nghiệm thu hoặc billing sai thứ tự.

## 5. Quy trình kiểm chứng end-to-end

### Bước 1. Khóa đường cơ sở và dữ liệu thử

Lưu bản điều khoản HD-07, phạm vi BG-07, bảng ánh xạ WBS, phương pháp tính tiền và bảng kết quả kỳ dự kiến. Tách rõ:

- **Bản chính hai kỳ:** TS, EX, AC, INV, PAY và CM trong mục 3.
- **Bản sao lập kế hoạch:** thử quá tải NV-07.
- **Bản sao ngân sách:** thử các đơn bổ sung và dịch vụ thuê ngoài ở mục 7.

Không cộng số liệu giữa các bản sao. Mỗi phép thử phải nêu trạng thái ban đầu và cách đưa dữ liệu trở về trạng thái đó.

### Bước 2. Kiểm chứng ngày 30/06

- WBS-10 đủ 12 giờ được duyệt, AC-06 xác nhận toàn bộ 12 giờ và chi hộ.
- WBS-20 có 8 giờ thực làm, chỉ 5 giờ được duyệt, nhưng khách hoãn toàn bộ. Vì vậy **không có giờ WBS-20 nào đủ điều kiện tính phí** cuối tháng 6.
- Xác nhận chỉ dòng M-10 đủ điều kiện nghiệp vụ để mở billing. M-20 phải tiếp tục bị giữ.
- Ghi nhận doanh thu tháng 6 theo nghiệm thu là 12.600.000; chưa có hóa đơn tháng 6.
- Kiểm tra 20 giờ thực làm vẫn tạo đủ chi phí tháng 6. Không loại 3 giờ bị trả khỏi chi phí chỉ vì hồ sơ tính phí chưa đủ.

Đặt thử tình huống người dùng chọn WBS-20, xác nhận mốc hoặc gỡ khóa thủ công trước AC-07. Kết quả yêu cầu là quy trình không cho phát hành sai; nếu cơ chế kỹ thuật cho phép, ghi nhận lỗ hổng kiểm soát thay vì kết luận ca đạt chỉ vì người thử đã tuân thủ đúng.

### Bước 3. Kiểm chứng INV-10 ngày 02/07

Đối chiếu hóa đơn 12.600.000 với AC-06, gồm 12.000.000 tiền công và 600.000 chi hộ. Kiểm tra:

- Đúng KH-07, HD-07, PS-07, WBS-10 và tiền tệ VND.
- Đúng kỳ hóa đơn tháng 7, không sửa ngược ngày hóa đơn về tháng 6 để làm khớp doanh thu.
- Khoản đã nghiệm thu chưa lập hóa đơn của WBS-10 được chuyển sang phải thu.
- Luồng kết hợp billing và ghi nhận doanh thu không làm phát sinh thêm 12.600.000 doanh thu tháng 7.
- Thử chọn lại cùng phạm vi AC-06: không được tạo một hóa đơn thu tiền lần hai cho cùng khối lượng.

Nếu quy trình SD thực tế tạo bút toán doanh thu khi billing, cơ chế ghi nhận/điều chỉnh đã chọn phải xử lý phần đã ghi nhận trước đó. Đối chiếu kết quả tổng hợp, không áp đặt rằng mọi SAP billing document chỉ hạch toán một bút toán chuyển khoản như mô hình học tập.

### Bước 4. Kiểm chứng 04/07 và 05/07

Ngày 04/07, TS-20R chỉ đổi trạng thái ba giờ cũ từ bị trả sang được duyệt. Tổng giờ thực làm vẫn là 20, tổng chi phí vẫn là 9.000.000. Không tạo thêm ba giờ làm, không tạo thêm 1.200.000 chi phí.

Tại cuối ngày 04/07, duyệt đủ 8 giờ vẫn chưa thay AC-07. Ngày 05/07, AC-07 mới đủ điều kiện nghiệm thu WBS-20 sau WBS-10. Đối chiếu doanh thu và INV-20 là 8.000.000 trước giảm giá. Khoản nội bộ 400.000 của WBS-20 không được thêm vào hóa đơn.

### Bước 5. Kiểm chứng thu tiền và giảm giá

PAY-07 được phân bổ 12.600.000 cho INV-10 và 6.000.000 cho INV-20. Sau phân bổ, INV-10 hết nợ, INV-20 còn 2.000.000. Ghi nhận tranh chấp để theo dõi, nhưng không tự giảm doanh thu hay xóa nợ.

Khi CM-07 được duyệt ngày 12/07, giảm 500.000 của INV-20. Truy vết thỏa thuận giảm, chứng từ điều chỉnh, ngày hạch toán và khoản phải thu còn lại 1.500.000. SAP hỗ trợ credit memo tham chiếu invoice hoặc credit memo request; chọn đúng luồng có trong giải pháp đang dùng và kiểm tra chứng từ FI đã thực sự cập nhật. Một đề nghị giảm giá chưa được duyệt không tương đương chứng từ giảm đã hạch toán. [SAP Help: Credit Memo and Debit Memo](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/1670b6535fe6b74ce10000000a174cb4.html).

## 6. Kiểm soát thay đổi phạm vi và điều kiện thương mại

### 6.1. Đề nghị thêm 2 giờ chưa được duyệt

Không thay báo giá 20 giờ thành 22 giờ, không cộng 2 giờ vào TS-20, doanh thu hay hóa đơn. Mở hồ sơ thay đổi riêng, chứa:

| Nội dung | Yêu cầu kiểm soát |
|---|---|
| Phạm vi | Công việc thêm là gì, thuộc WBS nào, có làm lại phạm vi cũ không? |
| Căn cứ | Ai đề nghị, tài liệu nào chứng minh, trạng thái đã duyệt hay chưa? |
| Tác động | Giờ, nhân lực, chi phí dự kiến, giá bán, lịch và điều kiện nghiệm thu |
| Quyết định | Ai được phê duyệt nội bộ; khách có chấp nhận phạm vi và giá mới không? |
| Cập nhật | Chỉ cập nhật hợp đồng, kế hoạch, billing và ngân sách theo quyết định đã duyệt |
| Kiểm thử lại | Đường cơ sở mới, mốc liên quan, chống tính trùng và quyền sửa đổi |

Nếu giả định hai giờ bổ sung được làm với đơn giá không đổi, tác động **dự kiến** là thêm 2.000.000 doanh thu và 800.000 chi phí nhân công. Đây chỉ là phân tích tác động, không phải giao dịch đã xảy ra và không đưa vào bảng kết quả DV-07.

SAP PS có Claim Management để quản lý sai lệch và dữ liệu chi phí ước tính; khả năng này có thể hỗ trợ hồ sơ yêu cầu. Việc tạo claim không tự chứng minh khách đã chấp nhận tăng giá hay cho phép xuất hóa đơn. [SAP Learning: Creating Claims for Projects](https://learning.sap.com/courses/exploring-logistics-projects-in-sap-s-4hana/creating-claims-for-projects-1).

### 6.2. Phân biệt các loại thay đổi

- **Bổ sung hồ sơ:** TS-20R chấp nhận ba giờ đã thực làm, không tăng khối lượng.
- **Thay đổi phạm vi:** đề nghị hai giờ mới đang chờ duyệt, chưa thuộc số thực hiện.
- **Thay đổi giá:** CM-07 giảm 500.000, không xóa tám giờ nghiệm thu.
- **Vượt chi phí:** chi phí/cam kết vượt ngưỡng ngân sách, chưa chắc được khách trả thêm.
- **Chậm thu tiền:** INV-20 chưa thu hết, không đồng nghĩa công việc chưa nghiệm thu.

Có ngân sách còn dư không làm hợp lệ một phạm vi chưa được khách duyệt. Ngược lại, khách chấp nhận tăng giá cũng không tự bổ sung ngân sách chi tiêu của WBS. Cần hai quyết định có dấu vết riêng.

### 6.3. Đối chứng phương thức tính tiền trước giảm giá

Đơn vị: triệu đồng. Chỉ so tổng tiền trước CM-07; không chạy đồng thời ba phương thức trên cùng hợp đồng.

| Phương thức giả định | Tiền công khi hoàn thành đủ phạm vi | Chi hộ riêng | Tổng phải tính trước giảm giá |
|---|---:|---:|---:|
| Theo giờ: 20 × 1 | 20 | 0,6 | 20,6 |
| Theo hai mốc: 12 + 8 | 20 | 0,6 | 20,6 |
| Trọn gói | 19 | 0,6 | 19,6 |

Hai dòng đầu bằng nhau về tổng tiền trong dữ liệu này, nhưng căn cứ tính tiền khác nhau: theo giờ kiểm soát số giờ hợp lệ; theo mốc kiểm soát điều kiện và giá trị mốc đã ký. Không suy ra mọi hợp đồng milestone đều lấy giờ nhân đơn giá.

Chưa có quy tắc phân bổ 19 triệu cho hai mốc của phương án trọn gói, nên không tự chia 12 và 7 triệu hoặc chia theo tỷ lệ giờ để kết luận doanh thu từng tháng. Nếu cần so theo kỳ, phải bổ sung điều khoản phân bổ và quy tắc ghi nhận cho phương án đó. CM-07 của bài chính cũng không tự động được áp dụng cho mọi hợp đồng giả định.

## 7. Thử cảnh báo và chặn vượt ngân sách trên bản sao độc lập

### 7.1. Trạng thái ban đầu

Dùng bản sao WBS-20 để thử trước nghiệm thu dịch vụ thuê ngoài:

- Ngân sách: **10 triệu**.
- Thực chi: **3,6 triệu**.
- Cam kết mở: **4 triệu**.
- Quy tắc mẫu: cảnh báo khi vượt **90%**, chặn khi vượt **100%**.

Mô hình tính giản lược cho phép thử này:

```text
Mức sử dụng = Thực chi + Cam kết mở
Tỷ lệ sử dụng = Mức sử dụng / Ngân sách × 100%
Khả dụng = Ngân sách − Mức sử dụng

Ban đầu: 3,6 + 4 = 7,6 triệu; tỷ lệ 76%; khả dụng 2,4 triệu.
```

Trong SAP, phải xác định rõ đối tượng kiểm tra, cơ sở ngân sách hay ngân sách giải phóng, phạm vi năm/tổng, chi phí được miễn và cách cộng đối tượng cấp dưới. Assigned values của dự án có thể phức tạp hơn phép cộng trên, nhất là khi có network hoặc order được gán. Vì vậy chỉ dùng công thức này khi cấu hình và dữ liệu thử đã được giới hạn tương ứng. [SAP Help: Assigned Values for Projects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/f711d553088f4308e10000000a174cb4.html).

### 7.2. Hai phép thử phải bắt đầu từ cùng trạng thái

| Ca | Dữ liệu thử | Mức sử dụng dự kiến | Kết quả cần thấy |
|---|---|---:|---|
| BUD-01 | Từ ban đầu, thêm đơn 2 triệu | 3,6 + 4 + 2 = 9,6; **96%** | Có cảnh báo; ghi nhận đúng phản ứng đã cấu hình |
| BUD-02 | Khôi phục ban đầu, thêm đơn 3 triệu | 3,6 + 4 + 3 = 10,6; **106%** | Bị chặn; không có cam kết mới được lưu do ca bị từ chối |

Không cộng đơn 3 triệu tiếp sau đơn 2 triệu của BUD-01. Nếu làm vậy, mức sử dụng thành 12,6 triệu và không còn kiểm tra đúng tình huống đề bài.

SAP availability control có thể dùng ngưỡng và phản ứng cảnh báo, cảnh báo kèm thông báo hoặc lỗi. Ngưỡng 90%/100% là thiết kế mẫu của bài, không phải giá trị mặc định bắt buộc của SAP. Khi kiểm chứng phải giữ cả thông báo và bằng chứng lưu thành công/bị từ chối, thay vì chỉ chụp phần trăm trên báo cáo. [SAP Help: Specifying Tolerance Limits](https://help.sap.com/docs/SAP_ERP/af00d39e5df1457d89e9e619c6b60196/5611d553088f4308e10000000a174cb4.html?locale=en-US).

Có thể bổ sung ca đúng 90% và đúng 100% để xác minh ý nghĩa “vượt” ở cấu hình cụ thể. Hai ca chính 96% và 106% tránh nhầm lẫn ở biên. Không báo đạt nếu phát hiện chỉ có cảnh báo ở 106% trong khi quy tắc yêu cầu chặn.

### 7.3. Nghiệm thu dịch vụ thuê ngoài và giải phóng cam kết

Lại bắt đầu từ trạng thái 3,6 triệu thực chi và 4 triệu cam kết:

| Trạng thái | Thực chi | Cam kết | Sử dụng | Khả dụng |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4 | 7,6 | 2,4 |
| Nghiệm thu 1,5 trên cam kết cũ | 5,1 | 2,5 | 7,6 | 2,4 |
| Đóng phần chưa thực hiện, giải phóng 2,5 | 5,1 | 0 | 5,1 | 4,9 |

Đơn vị: triệu đồng.

Phép thử giả định thời điểm nghiệm thu cập nhật thực chi và giảm cam kết tương ứng. Khi mô phỏng bằng quy trình mua dịch vụ, ghi rõ loại chứng từ và bước nào thực sự cập nhật CO trong hệ thống được dùng. Nếu quy trình cấu hình ghi chi phí ở thời điểm khác, phải thể hiện đúng chuỗi chứng từ đó; không đổi nhãn một màn hình thành “thực chi” cho khớp bảng.

Sai sót cần bắt: cộng thêm thực chi 1,5 nhưng giữ nguyên cam kết 4, làm mức sử dụng giả thành 9,1. Đối chiếu chi tiết đơn mua, nghiệm thu và cam kết còn lại để phân biệt cam kết chưa được giảm với chi phí phát sinh mới.

Không giải phóng phần cam kết vẫn còn nghĩa vụ thực hiện. Chỉ đóng 2,5 khi có căn cứ hủy phần chưa làm. Trước kết thúc bản sao, xác nhận cam kết về 0, xử lý giờ bị trả và kiểm tra quy tắc quyết toán theo đối tượng nhận đã cấu hình. Trong bản sao tập hợp chi phí nội bộ riêng, quy tắc mẫu chuyển 100% của 5,1 triệu về CC-20, số dư cần quyết toán về 0. Không coi đây là quy tắc mặc định cho dự án khách hàng. Khoản phải thu còn mở của bài chính vẫn phải theo dõi độc lập với trạng thái kỹ thuật dự án.

## 8. Bộ ca kiểm thử và hồ sơ bằng chứng

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| MS-01 | Ngày 30/06 có AC-06, WBS-10 đủ 12 giờ | Chỉ phạm vi WBS-10 và chi hộ được nghiệm thu/tính phí |
| MS-02 | Ngày 30/06 cố tính phí 5 giờ WBS-20 đã duyệt | Bị giữ vì chưa có nghiệm thu khách |
| MS-03 | Cố nghiệm thu WBS-20 trước WBS-10 | Không vượt được kiểm soát thứ tự đã thiết kế |
| MS-04 | Ngày 04/07 duyệt ba giờ cũ | Không tăng tổng giờ, không tăng chi phí, chưa tự mở quyền tính phí trước AC-07 |
| BI-01 | INV-10 sau AC-06, khác kỳ | Hóa đơn tháng 7 là 12,6; không lặp doanh thu đã ghi tháng 6 |
| BI-02 | Chạy lại billing cùng phạm vi AC-06 | Không tạo khoản thu trùng |
| BI-03 | Đưa 400.000 chi phí tự chịu lên INV-20 | Phát hiện và loại trước phát hành |
| CH-01 | Cộng 2 giờ đề nghị chưa duyệt | Không vào số thực hiện, doanh thu hay hóa đơn của bài chính |
| CH-02 | Tranh chấp 2 triệu ngày 08/07 | Giữ khoản phải thu; không tự đảo doanh thu/nghiệm thu |
| CH-03 | CM-07 giảm 0,5 ngày 12/07 | Giảm đúng kỳ, tham chiếu INV-20, phải thu còn 1,5 |
| BUD-01/02 | Hai đơn bổ sung từ trạng thái ban đầu | 96% cảnh báo; 106% chặn |
| BUD-03 | Nghiệm thu 1,5 rồi đóng phần còn lại | Cam kết 2,5 rồi 0; khả dụng cuối 4,9 |

Mỗi ca lưu tối thiểu: bản sao dữ liệu, điều khoản kiểm tra, khóa WBS và dòng chứng từ, trạng thái trước/sau, ngày chứng từ/ngày hạch toán, người phê duyệt, số tiền, thông báo hệ thống, chứng từ kế tiếp và kết luận đạt/chưa đạt.

**Không dùng một ảnh “billing thành công” làm bằng chứng cho cả quy trình.** Cần truy từ AC đến dòng billing, invoice, chứng từ kế toán và khoản mở; từ đơn mua đến nghiệm thu, chi phí và cam kết. Người kiểm thử phải tính lại độc lập ít nhất một dòng có tiền và một số dư cuối kỳ.

## 9. Tự đối chiếu kết quả DV-07

### 9.1. Cuối tháng 6: 20 giờ không đồng nghĩa 20 giờ được thu tiền

| Chỉ tiêu giờ | WBS-10 | WBS-20 | Tổng |
|---|---:|---:|---:|
| Thực làm | 12 | 8 | 20 |
| Được duyệt | 12 | 5 | 17 |
| Khách nghiệm thu | 12 | 0 | 12 |
| Đủ điều kiện tính phí | 12 | 0 | 12 |

Chi phí tháng 6:

```text
Nhân công = 20 × 400.000 = 8.000.000
Chi hộ thu lại = 600.000
Chi phí tự chịu = 400.000
Tổng chi phí = 9.000.000

Doanh thu nghiệm thu = 12 × 1.000.000 + 600.000 = 12.600.000
Lãi gộp tháng 6 = 12.600.000 − 9.000.000 = 3.600.000
```

Ngày 04/07, tổng giờ được duyệt tăng lên 20 nhưng tổng giờ thực làm không đổi. Ngày 05/07, tổng giờ nghiệm thu của dự án mới đạt 20.

### 9.2. Đối chiếu theo kỳ

Đơn vị: triệu đồng. Doanh thu và hóa đơn thuần đã trừ giảm giá đúng kỳ.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | Phải thu cuối kỳ | Đã nghiệm thu chưa lập hóa đơn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

Tháng 7: doanh thu 8 − 0,5 = 7,5; hóa đơn thuần 12,6 + 8 − 0,5 = 20,1. Hai chỉ tiêu không bằng nhau trong tháng vì INV-10 thuộc phần đã ghi nhận tháng 6.

Các phép kiểm tra cuối kỳ:

```text
Phải thu cuối tháng 7
= 0 + 20,1 − 18,6 = 1,5 triệu

Đã nghiệm thu chưa lập hóa đơn cuối tháng 7
= 12,6 + 8 − (12,6 + 8) = 0

Doanh thu cả dự án
= 12,6 + 8 − 0,5 = 20,1 triệu

Lãi gộp cả dự án
= 20,1 − 9 = 11,1 triệu
```

Công thức khoản chưa lập hóa đơn ở trên dùng giá trị nghiệm thu và hóa đơn trước giảm giá; CM-07 điều chỉnh một hóa đơn đã lập, không tạo khoản chưa lập hóa đơn mới. Không cộng hai số dư cuối tháng để tính số dư cả dự án. Có thể cộng luồng doanh thu, chi phí và tiền thu theo kỳ; số dư phải lấy tại thời điểm cuối cùng.

### 9.3. Đối chiếu theo WBS

| WBS | Doanh thu thuần | Chi phí | Lãi gộp |
|---|---:|---:|---:|
| WBS-10 | 12,6 | 12 × 0,4 + 0,6 = 5,4 | 7,2 |
| WBS-20 | 8 − 0,5 = 7,5 | 8 × 0,4 + 0,4 = 3,6 | 3,9 |
| Tổng | 20,1 | 9 | 11,1 |

Đơn vị: triệu đồng. Khoản chi hộ 0,6 làm tăng cả doanh thu và chi phí WBS-10 theo quy ước đề bài, không tạo lãi riêng. Khoản tự chịu 0,4 chỉ làm tăng chi phí WBS-20.

### 9.4. Sổ mô phỏng để kiểm tra không ghi doanh thu hai lần

Đây là bút toán logic minh họa, không phải tài khoản G/L hay định khoản bắt buộc của SAP:

| Sự kiện | Nợ | Có | Tác động doanh thu |
|---|---|---|---:|
| 30/06, AC-06 | Khoản đã nghiệm thu chưa lập hóa đơn 12,6 | Doanh thu 12,6 | +12,6 |
| 02/07, INV-10 | Phải thu khách hàng 12,6 | Khoản đã nghiệm thu chưa lập hóa đơn 12,6 | 0 |
| 05/07, AC-07 và INV-20 | Phải thu khách hàng 8 | Doanh thu 8 | +8 |
| 08/07, PAY-07 | Tiền 18,6 | Phải thu khách hàng 18,6 | 0 |
| 12/07, CM-07 | Giảm doanh thu 0,5 | Phải thu khách hàng 0,5 | −0,5 |

Chi phí 9 triệu được ghi riêng trong tháng 6; bài không quy định tài khoản đối ứng chi tiết của từng nguồn chi phí. Nếu giải pháp không có cơ chế ghi nhận tương ứng, dùng sổ mô phỏng này với khóa chứng từ/WBS và nêu rõ phần ngoài SAP. Không mô tả mô phỏng là chức năng đã cấu hình thành công.

Khác kỳ giữa AC-06 và INV-10 là hợp lệ nếu doanh thu tháng 6 vẫn đủ 12,6 triệu và INV-10 không tạo thêm doanh thu. Nếu báo cáo đích mất dòng ghi nhận tháng 6, việc hóa đơn đã xuất hiện không chữa được thiếu dữ liệu đó. Khi kết luận, phải kiểm tra đủ chuỗi chứng từ chứ không chỉ đối chiếu tổng hóa đơn với doanh thu.

## 10. Điều kiện kết luận đạt

Bài kiểm chứng chỉ đạt khi đồng thời thỏa:

- Phạm vi và thứ tự nghiệm thu đúng hợp đồng; duyệt giờ không bị dùng thay cho nghiệm thu.
- Billing có đúng căn cứ, giá trị và kỳ; không tính trùng, không đưa đề nghị chưa duyệt vào hóa đơn.
- Tháng 6 ghi đủ chi phí 9 triệu và doanh thu 12,6 triệu; tháng 7 không lặp doanh thu INV-10.
- Tranh chấp được tách khỏi giảm giá đã phê duyệt; phải thu cuối dự án còn 1,5 triệu.
- Các phương án thương mại được so riêng, không tự phân bổ giá trọn gói khi thiếu điều khoản.
- Bản sao ngân sách cho đúng phản ứng 96% cảnh báo và 106% chặn; việc chuyển cam kết thành thực chi không tính hai lần.
- Có dấu vết từ điều khoản đến chứng từ và số kế toán; nêu rõ kiểm soát nào tự động, thủ công hay mô phỏng.

Kết quả cuối cùng không chỉ là “đã ra hóa đơn”. Đó là một chuỗi có thể giải thích được: **được phép làm gì, đã thực hiện gì, khách chấp nhận gì, hệ thống tính phí gì, và số còn phải thu hoặc còn cam kết nằm ở đâu**.
