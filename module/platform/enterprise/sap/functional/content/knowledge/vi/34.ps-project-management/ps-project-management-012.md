# Quyết toán WBS về trung tâm chi phí hoặc tài sản đang hình thành theo loại dự án và đối chiếu số dư FI hoặc CO

## 1. Mục tiêu và phạm vi

Trong SAP Functional, người phụ trách PS phải giải thích được chi phí đang nằm ở đâu, đối tượng nào chịu chi phí sau chốt kỳ và chứng từ nào chứng minh việc chuyển đó. Bài học thuộc chương **Quản lý dự án SAP PS**, tập trung vào hai hướng quyết toán:

- Chi phí nội bộ chuyển từ WBS sang trung tâm chi phí.
- Chi phí dự án đầu tư đủ điều kiện vốn hóa chuyển từ WBS sang tài sản đang hình thành, thường gọi là **AuC**.

Sau bài học, bạn có thể chọn đối tượng nhận theo bản chất dự án, đọc quy tắc quyết toán, mô phỏng kết quả và đối chiếu số dư PS với CO hoặc FI-AA/FI-GL. Các ví dụ là dữ liệu học tập; không phải hướng dẫn tự quyết định chính sách vốn hóa của doanh nghiệp.

## 2. Quyết toán chuyển giá trị nào, đến đâu?

**Settlement**, trong bài này gọi là quyết toán, phân bổ giá trị từ đối tượng gửi sang đối tượng nhận. Chi phí thực tế ban đầu vẫn có dấu vết trên WBS; quyết toán tạo dòng ghi giảm ở đối tượng gửi và ghi tăng ở đối tượng nhận phù hợp.

Với dự án đầu tư, phần đủ điều kiện vốn hóa được chuyển sang AuC; phần không vốn hóa có thể chuyển sang đối tượng CO như trung tâm chi phí. Khi hoàn thành đầu tư, giá trị AuC được chuyển sang tài sản hoàn thành theo quy trình tương ứng. [SAP Learning: Period-End Closing Procedures](https://learning.sap.com/courses/discovering-the-basics-of-sap-s-4hana-project-system/executing-period-end-closing-activities_a362398a-e47c-45fd-b16f-39bce45fb32f)

| Câu hỏi nghiệp vụ | Hướng xử lý cần xem xét | Bằng chứng cần có |
|---|---|---|
| Đơn vị nội bộ nào chịu chi phí dự án? | WBS → trung tâm chi phí | Quy tắc được duyệt và dòng tăng chi phí tại bên nhận |
| Chi phí nào hình thành tài sản? | WBS → AuC đối với phần đủ điều kiện | Phê duyệt vốn hóa, quy tắc và giá trị tăng trên tài sản |
| Khách hàng đã trả tiền chưa? | Đối chiếu công nợ khách hàng riêng | Hóa đơn, chứng từ thu và khoản còn mở |
| Dịch vụ đã đủ căn cứ ghi nhận doanh thu chưa? | Kiểm tra nghiệm thu và phương pháp ghi nhận | Hồ sơ nghiệm thu, bút toán doanh thu đúng kỳ |

Không chọn AuC chỉ để làm số dư WBS bằng 0. Cũng không chuyển khoản phải thu sang trung tâm chi phí để “đóng hết dự án”. Đích đến cần phản ánh đúng nội dung nghiệp vụ.

Đối với dự án khách hàng, cần kiểm tra thiết kế quyết toán riêng của doanh nghiệp, có thể liên quan đến đối tượng lợi nhuận và dữ liệu phân tích kết quả. Quy tắc “100% về trung tâm chi phí” của bài thực hành dưới đây chỉ dành cho **bản sao tập hợp chi phí nội bộ**, không áp dụng mặc định cho toàn bộ dự án bán dịch vụ.

## 3. Các lớp cấu hình phải đọc cùng nhau

### 3.1. Settlement profile: những giới hạn được phép

Settlement profile xác định các loại đối tượng nhận được phép, cách phân chia và một số giá trị mặc định cho quy tắc. Trước khi nhập một trung tâm chi phí hoặc tài sản, phải kiểm tra profile của WBS có cho phép loại nhận đó hay không. Không chỉ nhìn vào việc mã đối tượng tồn tại. [SAP Glossary: Settlement Profile](https://help.sap.com/saphelp_em700_ehp01/helpdata/en/35/26b632afab52b9e10000009b38f974/content.htm?no_cache=true)

Nên lập phiếu kiểm tra thay vì ghi nhớ một mã profile mẫu:

| Thành phần | Điều cần xác nhận trong hệ thống thực hành |
|---|---|
| Project profile và WBS | Profile thực tế được áp dụng, đối tượng thực hay chỉ mang tính thống kê |
| Settlement profile | Loại nhận được phép và yêu cầu xử lý chi phí còn lại |
| Trung tâm chi phí | Mã, thời hạn hiệu lực, đơn vị tổ chức và trạng thái khóa |
| Đầu tư/AuC | Investment profile, tài sản liên kết, loại tài sản, phạm vi định giá |
| Kỳ hạch toán | Năm tài chính, kỳ quyết toán và kỳ ghi sổ được phép |
| Phạm vi lựa chọn | Chỉ WBS đang xét hay gồm WBS con, network và order liên quan |

Các mục trong phiếu là tiêu chí kiểm tra của bài, không phải tên trường giống nhau trên mọi phiên bản SAP.

### 3.2. Allocation structure và source structure khác nhau

**Allocation structure** nhóm các yếu tố chi phí nguồn và xác định cách quyết toán theo loại nhận: giữ yếu tố chi phí nguồn hoặc dùng yếu tố chi phí quyết toán.

**Source structure** chia chi phí thành các nhóm nguồn để mỗi nhóm có thể theo quy tắc nhận khác nhau. Hai cấu trúc không thay thế cho nhau. [SAP Help: Settlement Parameters](https://help.sap.com/docs/SAP_ERP_SPV/344eeec6ef34438dbce0a2cb90701130/3d87d0531d8b4208e10000000a174cb4.html?version=6.06.33)

Ví dụ về thiết kế kiểm thử: nhóm CAP tập hợp chi phí đủ điều kiện vốn hóa; nhóm EXP tập hợp chi phí phải ghi nhận vào chi phí kỳ. Kiểm tra từng nhóm riêng, không dùng tổng WBS để che một nhóm bị bỏ sót.

Nếu quy tắc có source assignment, tỷ lệ phân bổ phải được hiểu trên tập chi phí thuộc assignment đó. Chẳng hạn “CAP: 100% về AuC; EXP: 100% về CC” không phải chuyển 200% tổng chi phí. [SAP Help: Settlement Rule with Source Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6bcb3e6679b4a31a9441939ec9430db/b6a1c6535e601e4be10000000a174cb4.html)

### 3.3. Distribution rule: ai nhận, nhận bao nhiêu, trong thời gian nào?

Với mỗi dòng phân bổ, kiểm tra loại đối tượng nhận, mã nhận, tỷ lệ hoặc cơ sở chia, loại quyết toán và thời hạn hiệu lực. Nếu có nhiều dòng, phải kiểm tra chúng có đồng thời hiệu lực trong kỳ đang chạy hay không. [SAP Help: Distribution Rule](https://help.sap.com/docs/SAP_ERP_SPV/8cf202ad62c04521b934c06b4a898efd/3a87d0531d8b4208e10000000a174cb4.html)

Đừng nhầm loại quyết toán trên dòng quy tắc với **processing type** của lượt chạy. Processing type quyết định những quy tắc nào được lựa chọn; xử lý định kỳ và xử lý toàn bộ có phạm vi khác nhau. Một lượt định kỳ thành công chưa chứng minh mọi số dư lũy kế đã được xử lý hết. [SAP Help: Processing Types for Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/9bf1ca4dcaba476ca991e420b50f92e0.html?locale=enUS)

### 3.4. Tài khoản quyết toán không được tự suy ra

Tài khoản/yếu tố chi phí quyết toán phụ thuộc allocation structure, loại nhận và cấu hình kế toán. Đặc biệt, chi phí nguồn thứ cấp như phân bổ hoạt động nội bộ cần cách ánh xạ phù hợp khi chuyển sang AuC; không mặc định mọi yếu tố chi phí nguồn đều có thể dùng nguyên trạng. [SAP Help: G/L Accounts and Cost Elements for Settlement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6bcb3e6679b4a31a9441939ec9430db/62a1c6535e601e4be10000000a174cb4.html)

Bài học dùng tên tài khoản theo chức năng. Không gán một số tài khoản VND cụ thể cho mọi hệ thống.

## 4. Quy trình thực hành có kiểm soát

Chỉ thực hiện trên môi trường đào tạo được phép. Nếu không có môi trường SAP phù hợp, dùng sổ mô phỏng và ghi rõ đây là kiểm thử logic, chưa kiểm chứng cấu hình hoặc chứng từ SAP.

### Bước 1: Chốt phạm vi và số liệu đầu vào

Ghi vào biên bản kiểm thử:

- Dự án, WBS gửi, đối tượng nhận và bản sao dữ liệu.
- Company code, controlling area, năm/kỳ tài chính.
- Ledger, loại tiền và phạm vi định giá nếu có.
- Ngày hạch toán và thời điểm chốt dữ liệu theo giờ Việt Nam.
- Các chứng từ chi phí, điều chỉnh, quyết toán trước đó và khoản cam kết còn mở.

Nếu năm tài chính không trùng năm dương lịch, phải ánh xạ ngày sang kỳ tài chính đúng. Không mặc định tháng 6 luôn là kỳ 06 trên mọi hệ thống.

### Bước 2: Kiểm tra dữ liệu trước quyết toán

Tách ba loại số:

1. **Chi phí thực tế** đã ghi nhận.
2. **Cam kết mở** của đơn mua/dịch vụ chưa thực hiện hết.
3. **Chi phí đã quyết toán** sang đối tượng nhận.

Trong sổ mô phỏng này, cam kết chưa phải chi phí thực tế để chuyển sang CC hoặc AuC. Muốn kết luận dự án đã xử lý xong nghĩa vụ mua hàng, phải kiểm tra riêng phần cam kết còn mở.

Đối với cấu trúc nhiều cấp, chọn rõ cách chuyển trực tiếp ra ngoài dự án hoặc chuyển qua các cấp WBS. Trường hợp qua nhiều cấp cần theo dõi cả lượt nhận ở cấp trên và lượt chuyển tiếp, tránh cộng chúng thành chi phí phát sinh mới. [SAP Learning: Direct and Multilevel Settlement](https://learning.sap.com/courses/discovering-the-basics-of-sap-s-4hana-project-system/executing-period-end-closing-activities_a362398a-e47c-45fd-b16f-39bce45fb32f)

### Bước 3: Chạy thử và đọc kết quả theo từng đối tượng

Trên các phiên bản hỗ trợ, dùng chức năng quyết toán thực tế của dự án/WBS. CJ88 là giao dịch quyết toán riêng dự án trong môi trường SAP GUI phù hợp; môi trường Fiori có thể cung cấp ứng dụng **Run Settlement - Actual**. Không coi mã giao dịch là điều kiện bắt buộc của mọi bản triển khai. [SAP Help: Actual Settlement Overview](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880888.html)

Bắt đầu bằng **test run**. Lưu tham số, thông báo, danh sách sender/receiver và giá trị dự kiến. Chạy thử không phải đã ghi sổ. Khi thử đạt và người có thẩm quyền cho phép, mới thực hiện update run trong sandbox rồi lấy số chứng từ thực tế. Ứng dụng hỗ trợ xem giá trị, lỗi và các chứng từ liên quan để phân tích kết quả. [SAP Help: Run Settlement - Actual](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/65511a912abd45518fdab7d995304e47.html?locale=en-US&source=productlink-webassistant)

### Bước 4: Đối chiếu sau chạy và thử kiểm soát lặp

Đọc lại số dư bằng đúng bộ lọc trước chạy. Kiểm tra:

- Giá trị ghi giảm sender bằng giá trị phân bổ đến các receiver trong cùng cơ sở so sánh.
- Receiver đúng mã, đúng nhóm nguồn và đúng kỳ.
- Giá trị chưa xử lý còn lại có giải thích bằng chứng từ.
- Không có chi phí mới, doanh thu, hóa đơn hoặc thu tiền bị tự tạo trong sổ mô phỏng.

Trong bài thực hành, lượt kiểm tra lại với dữ liệu và quy tắc không đổi phải cho thấy tổng lũy kế không bị nhân đôi. Nếu kết quả khác, giữ log và truy nguyên trước khi chạy tiếp; không tự ghi tay một bút toán bù để làm đẹp số dư.

## 5. Đọc số dư CO và FI như thế nào?

### 5.1. WBS về trung tâm chi phí

Trong mô hình chỉ phân bổ nội bộ, quyết toán thay đổi đối tượng chịu chi phí. Phép kiểm tra trọng tâm là dòng ghi giảm WBS và dòng ghi tăng trung tâm chi phí. Không cộng cả chi phí gốc WBS lẫn giá trị receiver rồi coi đó là chi phí mới của doanh nghiệp.

Trên SAP S/4HANA, dữ liệu FI và CO cùng dựa trên các dòng của Universal Journal; việc cùng nền dữ liệu không loại bỏ nhu cầu kiểm tra kỳ, ledger, loại tiền và bộ lọc báo cáo. [SAP Help: Controlling and Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a5d00372f8da43ccb8539d37d0c23d06.html)

Với SAP ERP/ECC hoặc thiết kế tích hợp khác, cách hiển thị chứng từ CO và FI có thể khác. Đừng kết luận quyết toán nội bộ lỗi chỉ vì không thấy một hóa đơn FI mới.

### 5.2. WBS về AuC

Ở nhánh đầu tư, cần đối chiếu thêm giá trị tài sản với sổ cái. Số dư WBS bằng 0 không đủ chứng minh vốn hóa đúng. Phải kiểm tra đúng AuC, đúng phần chi phí được phép vốn hóa và đúng cơ sở định giá.

Công thức đối chiếu cho mô hình đơn giản của bài:

```text
Số dư chi phí cần quyết toán cuối kỳ
= Số dư đầu kỳ + Chi phí tăng ròng trong kỳ
  - Giá trị quyết toán ròng trong kỳ

Giá trị tăng ròng tại các đối tượng nhận
= Giá trị quyết toán ròng ra khỏi sender
```

Các công thức chỉ áp dụng cho tập chi phí được chọn. Nếu có nhiều loại tiền, chênh lệch định giá, số dư đầu kỳ, đảo quyết toán hoặc nhiều cấp WBS, phải mở rộng bảng cầu nối thay vì ép hai tổng khác phạm vi bằng nhau.

### 5.3. Phiếu đối chiếu tối thiểu

| Nội dung | Trước chạy | Phát sinh do lượt chạy | Sau chạy |
|---|---:|---:|---:|
| Chi phí gốc trên WBS | Theo chứng từ | Không thay bằng chứng từ giả | Vẫn truy được |
| Ghi giảm quyết toán WBS | Lũy kế cũ | Giá trị mới/đảo | Lũy kế mới |
| Số dư cần xử lý WBS | Số đầu | Biến động ròng | Số cuối |
| Chi phí nhận tại CC | Số đầu của tập đang xét | Tăng/giảm do quyết toán | Số cuối |
| Giá trị nhận tại AuC nếu có | Theo tài sản | Giá trị vốn hóa ròng | Theo tài sản |
| Công nợ khách hàng | Số đang mở | Chỉ thay nếu có chứng từ công nợ riêng | Theo sổ khách hàng |

Mỗi số trên phiếu cần dẫn về chứng từ và dòng. Giữ dấu Nợ/Có hoặc quy ước dấu nhất quán; không so sánh số tuyệt đối rồi bỏ qua một dòng đảo.

## 6. Bài thực hành DV-07: bản sao chi phí nội bộ

### 6.1. Đề bài

Dùng **bản sao tập hợp chi phí nội bộ** của PS-07, WBS-20. Không cộng giao dịch thử vào kết quả dự án dịch vụ gốc. Bản sao chỉ xét chi phí, không mang doanh thu hay phải thu sang phép thử quyết toán.

Đơn vị: triệu đồng, VND, bỏ qua thuế.

- Ngân sách WBS-20: 10.
- Thực chi ban đầu: 3,6.
- Cam kết mở ban đầu: 4.
- Nghiệm thu dịch vụ thuê ngoài 1,5 trên chính cam kết 4 đó.
- Đóng phần chưa thực hiện và giải phóng cam kết còn lại.
- Quy tắc mẫu chuyển **100% chi phí thực tế 5,1** về trung tâm chi phí **CC-20**.
- Tập chi phí nhận tại CC-20 trong phép thử có số đầu bằng 0; không giả định toàn bộ trung tâm chi phí ngoài đời có số dư bằng 0.
- Giữ ba giờ TS-20 từng bị trả về trong luồng xử lý hồ sơ. TS-20R chỉ duyệt lại ba giờ cũ, không tạo thêm giờ làm hay chi phí.

Yêu cầu:

1. Tính thực chi và cam kết sau nghiệm thu, rồi sau giải phóng.
2. Lập quy tắc nhận và dự kiến kết quả quyết toán.
3. Giải thích vì sao số dư WBS có thể về 0 nhưng chi phí dự án không biến mất.
4. Xác định khoản phải thu của dự án dịch vụ gốc có bị xóa theo hay không.
5. Đề xuất bằng chứng đủ để người khác kiểm tra lại kết quả.

**Dừng ở đây và tự lập bảng trước khi xem phần đối chiếu.**

### 6.2. Tự đối chiếu số liệu

| Trạng thái bản sao | Thực chi lũy kế | Cam kết mở | Ghi giảm quyết toán lũy kế | Số dư chi phí cần quyết toán |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4,0 | 0 | 3,6 |
| Sau nghiệm thu 1,5 | 5,1 | 2,5 | 0 | 5,1 |
| Sau đóng phần chưa thực hiện | 5,1 | 0 | 0 | 5,1 |
| Sau quyết toán 100% về CC-20 | 5,1 | 0 | 5,1 | 0 |

Các phép tính:

```text
Thực chi sau nghiệm thu = 3,6 + 1,5 = 5,1
Cam kết sau nghiệm thu = 4,0 - 1,5 = 2,5
Cam kết sau giải phóng = 2,5 - 2,5 = 0
Khả dụng theo quy ước bài, trước quyết toán = 10 - 5,1 - 0 = 4,9

WBS-20: chi phí gốc 5,1 - ghi giảm quyết toán 5,1 = 0
CC-20: giá trị nhận thêm của tập thử = 5,1
```

Nghiệm thu không làm tổng sử dụng tăng thêm 1,5 trên cả thực chi và cam kết cũ. Nó chuyển 1,5 từ cam kết sang thực chi. Việc đóng phần chưa thực hiện cũng không tạo một khoản giảm chi phí 2,5: phần đó vốn chưa phát sinh.

Giá trị khả dụng 4,9 ở đây thuộc quy ước ngân sách của tình huống trước quyết toán. Không suy ra ngân sách được hoàn lại toàn bộ chỉ vì WBS sau quyết toán có số dư 0. Khi đối chiếu báo cáo ngân sách SAP, cần ghi nhận riêng cách hệ thống xử lý ghi giảm quyết toán trong kiểm soát ngân sách.

### 6.3. Sổ mô phỏng nếu không có chức năng tương ứng

Dùng hai dòng sau để thể hiện **luồng CO**, không giả làm số chứng từ SAP:

| Mã mô phỏng | Đối tượng | Diễn giải | Giá trị |
|---|---|---|---:|
| SIM-SET-01/1 | WBS-20 | Ghi giảm do quyết toán chi phí | -5,1 |
| SIM-SET-01/2 | CC-20 | Nhận chi phí quyết toán | +5,1 |

Ghi rõ trong biên bản: “Mô phỏng theo đối tượng chi phí, chưa kiểm tra tài khoản, quy tắc hệ thống, trạng thái và chứng từ SAP”. Phần mềm bảng tính chỉ chứng minh được phép tính, không chứng minh một profile thật cho phép receiver đó.

### 6.4. Giữ nguyên kết quả dự án dịch vụ gốc

Trong dự án DV-07 gốc, chi phí không vốn hóa. Tổng chi phí vẫn là 9, doanh thu sau giảm giá là 20,1 và lãi gộp là 11,1 triệu. Bản sao chi phí 5,1 không được cộng thêm vào các số này.

Sau PAY-07 ngày 08/07/2026, INV-20 còn tranh chấp 2 triệu. CM-07 ngày 12/07/2026 giảm 0,5 triệu theo thỏa thuận hai bên, nên phải thu còn **1,5 triệu**. Quyết toán chi phí và trạng thái kỹ thuật dự án không thay cho chứng từ thanh toán hoặc xử lý công nợ này.

## 7. Ví dụ độc lập: phân biệt phần AuC và phần chi phí kỳ

Đây là ví dụ tự tạo để luyện đối chiếu, **không thuộc DV-07 và không cộng vào PS-07**.

Giả sử dự án đầu tư DT-A có WBS-A nhận 40 triệu chi phí; không có số dư đầu kỳ, thuế, chênh lệch tỷ giá hoặc quyết toán trước. Theo phê duyệt trong ví dụ:

- 32 triệu thuộc nhóm CAP, đủ điều kiện chuyển vào AuC-A.
- 8 triệu thuộc nhóm EXP, do CC-A chịu.
- Mỗi nhóm dùng quy tắc nhận 100% riêng; toàn bộ ánh xạ và phạm vi định giá đã được kiểm tra phù hợp.

### 7.1. Tự lập bảng đích đến

Trước khi xem đáp án, tính:

1. Số dư cần quyết toán của WBS-A sau chuyển đủ hai nhóm.
2. Giá trị tăng của AuC-A và CC-A.
3. Sai lệch nếu chỉ quyết toán CAP rồi tuyên bố WBS đã hoàn tất.
4. Cách tránh ghi nhận chi phí hai lần khi tổng hợp báo cáo.

### 7.2. Kết quả đối chiếu

| Chỉ tiêu trong tập ví dụ | Trước quyết toán | Biến động quyết toán | Sau quyết toán |
|---|---:|---:|---:|
| Số dư chi phí WBS-A | 40 | -40 | 0 |
| Giá trị AuC-A | 0 | +32 | 32 |
| Chi phí nhận tại CC-A | 0 | +8 | 8 |

Cầu nối tổng giá trị: **40 = 32 + 8**. Nếu chỉ CAP được xử lý, WBS còn 8; không được ép 8 còn lại vào AuC để xóa số dư.

Với giả định định giá đơn giản của ví dụ, tác động vốn hóa có thể đọc theo logic “tăng tài sản 32, đối ứng tài khoản vốn hóa/điều chỉnh chi phí 32”; số tài khoản và chứng từ chính xác phải lấy từ cấu hình thực tế. Tám triệu chuyển về CC-A vẫn là phần chi phí kỳ của tập đang xét. Chuyển chi phí nội bộ sang CC không có nghĩa ghi thêm 8 triệu chi phí doanh nghiệp lần thứ hai.

Khi hoàn thành đầu tư và thực hiện chuyển toàn bộ 32 triệu sang tài sản hoàn thành, phép đối chiếu riêng cho bước đó là: AuC giảm 32, tài sản hoàn thành tăng 32. Không coi lần chuyển này là thêm 32 triệu chi phí mua sắm mới. Trên sổ tài sản và FI-GL, so cùng kỳ, ledger, tiền tệ và phạm vi định giá tương ứng.

## 8. Chẩn đoán sai lệch và sửa có dấu vết

| Hiện tượng | Điểm cần kiểm tra trước | Cách xử lý trong bài thực hành |
|---|---|---|
| Không chọn được CC hoặc tài sản | Loại nhận được phép, hiệu lực, trạng thái đối tượng | Ghi nhận lỗi cấu hình/dữ liệu, không đổi sang mã bất kỳ |
| Một nhóm chi phí không được chuyển | Bao phủ yếu tố chi phí nguồn và source assignment | Liệt kê các dòng còn lại, đối chiếu nhóm CAP/EXP |
| Chạy thử thành công nhưng số dư không đổi | Đang xem test run hay update run | Kiểm tra log và chứng từ, không tự cho rằng đã ghi sổ |
| Tổng WBS bằng 0 nhưng AuC sai | Receiver và phân loại chi phí | Đối chiếu lại từng nhóm, không chấp nhận chỉ số tổng |
| Báo cáo PS và CO khác nhau | Kỳ/lũy kế, tiền tệ, phạm vi WBS, dòng quyết toán | Dùng một bộ lọc chung rồi truy từng dòng chênh |
| WBS hết số dư nhưng còn đơn mua mở | Cam kết và phần chưa thực hiện | Xử lý hồ sơ mua hàng riêng, không xóa chi phí thực tế |
| Dự án đã xử lý kỹ thuật nhưng còn phải thu | Sổ khách hàng và khoản đang tranh chấp | Theo dõi 1,5 triệu của DV-07 độc lập |
| Chi phí bị đếm hai lần | Cộng chi phí gốc với số nhận từ quyết toán | Lập cầu nối, loại ảnh hưởng chuyển nội bộ khi tổng hợp |

Nếu đã quyết toán sai đích, không chỉ sửa quy tắc rồi coi lịch sử đã được sửa. Phải xác định chứng từ cũ và phương án đảo/chạy lại được phép. SAP yêu cầu đảo theo trình tự ngược các lượt quyết toán liên quan; nên thử đảo trước khi cập nhật dữ liệu thực. [SAP Help: Settlement Reversal for a WBS Element](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/a9a5b9fd76ac481abf6893dba930ab15.html?version=2022.3_UPA)

Không tự sửa trực tiếp dòng dữ liệu kế toán hoặc ghi thêm một bản sao chi phí nguồn để bù receiver sai.

## 9. Tiêu chí hoàn thành bài

Hồ sơ thực hành được coi là đủ khi người kiểm tra khác có thể xác nhận:

- Đã phân biệt bản sao chi phí DV-07 với dự án dịch vụ gốc và ví dụ đầu tư DT-A.
- Có quy tắc nhận, nguồn chi phí, thời hạn và tham số lượt chạy.
- Đã phân biệt test run, update run hoặc mô phỏng ngoài hệ thống.
- Với bản sao DV-07: thực chi 5,1; cam kết 0; CC-20 nhận thêm 5,1; số dư chi phí cần quyết toán WBS-20 bằng 0.
- Với ví dụ DT-A: WBS-A bằng 0; AuC-A tăng 32; CC-A nhận 8.
- Chứng từ nguồn và dòng quyết toán đều truy được; không cộng lại giá trị chuyển nội bộ.
- Khoản phải thu 1,5 triệu của dự án dịch vụ gốc vẫn được theo dõi riêng.
- Mọi khoản chưa xử lý hoặc giới hạn của mô phỏng đều được nêu rõ.

**Điểm cần nhớ:** chọn đúng đối tượng nhận trước khi làm hết số dư. Kết quả quyết toán chỉ đáng tin khi số dư sender, giá trị receiver và chứng từ FI/CO liên quan nối được với nhau trong cùng phạm vi đối chiếu.

