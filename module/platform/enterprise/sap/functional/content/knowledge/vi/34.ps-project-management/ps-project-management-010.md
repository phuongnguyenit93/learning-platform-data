# Đối chiếu giá trị nghiệm thu, hóa đơn và doanh thu cùng kỳ theo từng phần tử WBS

## 1. Mục tiêu và phạm vi

Bài học thuộc chương **Quản lý dự án SAP PS** của **SAP_FUNCTIONAL**. Trọng tâm là kiểm chứng luồng dữ liệu giữa quản lý dự án, bán hàng và kế toán: phần việc khách đã nghiệm thu có đi đúng WBS, đúng kỳ doanh thu, đúng hóa đơn và đúng khoản phải thu hay không.

Sau bài học, bạn có thể:

- Lập bảng đối chiếu theo **dự án × WBS × kỳ**, truy ngược đến chứng từ và dòng.
- Phân biệt giờ thực làm, giờ được duyệt, giờ khách nghiệm thu, giá trị hóa đơn và doanh thu đã ghi nhận.
- Giải thích chênh lệch hợp lệ do khác kỳ, đồng thời phát hiện dòng bị thiếu, ghi trùng hoặc gán sai WBS.
- Kiểm tra số dư đã nghiệm thu chưa lập hóa đơn và phải thu mà không cộng lẫn số phát sinh với số dư.
- Xác định bằng chứng cần có trước khi kết luận báo cáo tháng đã đầy đủ.

**Quy ước học tập:** dùng tình huống **DV-07 · Dự án dịch vụ qua hai kỳ**. Doanh thu phát sinh khi khách nghiệm thu; chi phí ghi ở tháng phát sinh, không vốn hóa. Đây là giả định để thử báo cáo, không phải kết luận về chuẩn mực kế toán hay cấu hình mặc định của SAP. Bài học không thực hiện giao dịch trên hệ thống thật.

### “Cùng kỳ” có nghĩa gì?

Cùng kỳ nghĩa là các cột được đặt trên cùng một trục thời gian đã xác định. Nó **không buộc nghiệm thu, hóa đơn, doanh thu và thu tiền phải bằng nhau trong từng tháng**.

Ví dụ, khách nghiệm thu tháng 6 nhưng hóa đơn lập tháng 7. Nếu quy tắc ghi nhận là tại nghiệm thu, doanh thu tháng 6 vẫn có thể đúng dù hóa đơn tháng 6 bằng 0. Điều cần chứng minh là phần chênh lệch được theo dõi và chuyển tiếp đầy đủ, không bị mất hoặc ghi doanh thu lần hai.

## 2. Hiểu đúng các lớp dữ liệu trước khi so sánh

### 2.1. Những đại lượng không thể dùng thay nhau

| Đại lượng | Bằng chứng chính | Ý nghĩa trong bài |
|---|---|---|
| Giờ thực làm | Bảng giờ, xác nhận công việc | Cơ sở chi phí nội bộ, kể cả giờ bị trả hồ sơ |
| Giờ được duyệt | Trạng thái duyệt nội bộ | Chưa đủ để khẳng định khách đã nghiệm thu |
| Giá trị nghiệm thu | Biên bản khách chấp nhận, phạm vi và dòng dịch vụ | Cơ sở ghi nhận doanh thu theo quy ước DV-07 |
| Giá trị hóa đơn thuần | Hóa đơn và chứng từ giảm giá liên quan | Giá trị đã lập hóa đơn sau giảm giá đúng kỳ |
| Doanh thu thuần đã ghi nhận | Dòng kế toán kết quả kinh doanh và điều chỉnh ghi nhận liên quan | Giá trị ảnh hưởng kết quả của kỳ, không chỉ là tổng hóa đơn |
| Đã nghiệm thu chưa lập hóa đơn | Sổ chi tiết theo phần nghiệm thu còn chưa chuyển sang hóa đơn | Số dư chuyển kỳ, không phải doanh thu cộng thêm |
| Phải thu | Dòng công nợ, giảm giá và thanh toán được phân bổ | Khoản còn phải thu khách tại ngày chốt |
| Thu tiền | Chứng từ nhận tiền và đối trừ | Không phải căn cứ tự động ghi nhận doanh thu trong bài |

Trong bài này, “giá trị nghiệm thu thuần của kỳ” là giá trị nghiệm thu mới trừ giảm giá được ký trong kỳ. Giảm giá tháng 7 có thể liên quan đến phần nghiệm thu trước đó; phải giữ liên kết đến chứng từ gốc để giải thích.

Không gọi mọi giờ chưa xuất hóa đơn là “doanh thu chưa lập hóa đơn”. Giờ chưa được khách nghiệm thu chưa đạt điều kiện ghi nhận theo quy ước của tình huống.

### 2.2. Đặt WBS vào luồng SAP

Trong SAP PS cổ điển, phần tử nhận chi phí và phần tử nhận doanh thu có các chỉ báo nghiệp vụ tương ứng. SAP nêu rằng WBS muốn nhận doanh thu phải là **billing element**; muốn nhận chi phí thực tế và cam kết phải là **account assignment element**. Cần kiểm tra cấu trúc thật thay vì mặc nhiên coi mọi WBS đều nhận được cả hai loại giá trị. [SAP Help: Basic Data](https://help.sap.com/docs/SAP_ERP_SPV/01032ef9a74b4326998a66f9c408d6d2/e272bb53707db44ce10000000a174cb4.html).

Đối với resource-related billing trong PS, SAP mô tả việc liên kết SD với dự án qua dòng sales order được gán cho billing element. DIP profile quyết định dữ liệu được đưa vào và cách tổng hợp cho billing request. Vì vậy, có chi phí trên WBS chưa có nghĩa là toàn bộ chi phí đó đã được phép lập hóa đơn. [SAP Help: Billing Process (PS)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/6618c353b677b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Áp dụng vào việc đối chiếu:

1. Xác định WBS thực hiện công việc.
2. Xác định WBS nhận chi phí.
3. Xác định billing element và dòng sales order liên quan.
4. Xác định dòng hóa đơn, chứng từ FI và phần doanh thu đã ghi nhận.
5. Nếu các cấp WBS khác nhau, dùng bảng ánh xạ có căn cứ trước khi tổng hợp.

Nếu hệ thống chỉ ghi doanh thu ở WBS cha nhưng báo cáo cần WBS-10 và WBS-20, phải có chi tiết nguồn hoặc quy tắc phân bổ được duyệt. Không tự chia doanh thu theo tỷ lệ chi phí, số giờ hay ngân sách để làm cho bảng cân.

### 2.3. Không đồng nhất doanh thu trên báo cáo PS với doanh thu ghi nhận của kỳ

SAP có các phương pháp results analysis để xác định kết quả theo kỳ. Dữ liệu tại billing element có thể bao gồm giá trị của các đối tượng cấp dưới. Phương pháp và quy tắc hạch toán quyết định phần điều chỉnh được chuyển sang FI. Do đó, phải xác định báo cáo đang thể hiện doanh thu từ billing, giá trị tính toán hay kết quả đã hạch toán; không cộng chúng như ba nguồn doanh thu độc lập. [SAP Learning: Performing Results Analysis](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-results-analysis).

**Lựa chọn mô phỏng của bài:** dùng sổ sự kiện dịch vụ và sổ bút toán minh họa, ghi rõ phần ghi nhận tại nghiệm thu và phần chuyển sang phải thu khi xuất hóa đơn. Không gán một mã results analysis hay một chức năng revenue recognition bất kỳ rồi khẳng định nó tự tạo đúng kết quả DV-07.

Nếu triển khai trong sandbox có SAP, cần ghi lại phiên bản, mô hình dự án, cơ chế ghi nhận doanh thu và cấu hình được dùng. Nếu không có chức năng tương ứng, dùng bảng đối chiếu mô phỏng; ghi rõ phần nào nằm ngoài SAP và không trình bày số mô phỏng như chứng từ SAP đã phát sinh.

## 3. Thiết kế bộ đối chiếu

### 3.1. Chốt phạm vi trước khi trích dữ liệu

Một bảng đối chiếu chỉ có ý nghĩa khi các nguồn dùng cùng phạm vi.

| Tham số | Điều cần thống nhất |
|---|---|
| Tổ chức | Company code, controlling area và phạm vi hợp đồng được chọn |
| Đối tượng | PS-07; tách WBS-10 và WBS-20; không lấy dự án khác |
| Thời gian | Tháng 6 và tháng 7 năm 2026; chốt tháng theo giờ Việt Nam |
| Kỳ kế toán | Ánh xạ ngày hạch toán sang kỳ của fiscal year variant thực tế |
| Tiền tệ | VND; bảng kết quả trình bày triệu đồng; bỏ qua thuế |
| Loại giá trị | Số thực tế, không trộn plan, budget hoặc commitment vào doanh thu |
| Cơ sở doanh thu | Ghi nhận tại nghiệm thu theo quy ước DV-07 |
| Trạng thái chứng từ | Tách bản nháp, đã ghi sổ, hủy và chứng từ thay thế |
| Dấu | Chuẩn hóa doanh thu và hóa đơn tăng là dương; giảm giá là số giảm |
| Cấp tổng hợp | WBS chi tiết trước, dự án sau; tránh cộng cả cha lẫn con |

Giữ riêng ngày công việc, ngày nghiệm thu, ngày hóa đơn, ngày hạch toán và thời điểm dữ liệu được nạp vào báo cáo. Một dòng nạp ngày 03/07 vẫn có thể thuộc tháng 6 nếu ngày hạch toán gốc là 30/06 và dữ liệu gốc được giữ đúng.

Không ép mọi nguồn về kỳ theo ngày hóa đơn. Việc đó làm mất doanh thu tháng 6 trong tình huống này.

### 3.2. Khóa và các trường tối thiểu

Ở mức sổ dịch vụ của bài, cần giữ:

- Dự án, WBS, năm, mã chứng từ và dòng.
- Loại sự kiện: giờ công, nghiệm thu, hóa đơn, giảm giá, thu tiền, chi phí, ghi nhận doanh thu hoặc chuyển khoản chưa lập hóa đơn.
- Mã tham chiếu đến dòng gốc: bảng giờ, nghiệm thu hoặc hóa đơn.
- Số lượng, đơn giá, số tiền, tiền tệ.
- Ngày nghiệp vụ, ngày hạch toán, thời điểm lấy số.
- Trạng thái phê duyệt, trạng thái khách nghiệm thu và trạng thái ghi sổ.

Khi lấy từ nhiều hệ thống hoặc sổ kế toán, bổ sung hệ thống nguồn, company code, ledger và định danh chứng từ kế toán cần thiết để khóa không bị trùng. Không dùng riêng số hóa đơn làm khóa toàn cục.

Một biên bản có thể liên quan đến nhiều dòng bảng giờ; một hóa đơn cũng có thể gom nhiều dòng nghiệm thu. Hãy lập bảng liên kết và phân bổ số tiền có kiểm soát. Nếu nối một hóa đơn 12,6 triệu với 12 dòng giờ rồi cộng số tiền hóa đơn trên từng dòng, báo cáo sẽ nhân số tiền lên 12 lần.

**Nguyên tắc kiểm tra liên kết:** tổng phần tiền phân bổ phải bằng tiền của chứng từ nguồn; số chứng từ chưa ánh xạ phải được đưa vào danh sách ngoại lệ, không bị loại bỏ âm thầm.

### 3.3. Các công thức dùng trong DV-07

Quy ước cho mỗi WBS và mỗi kỳ:

- `A`: nghiệm thu mới trong kỳ, chưa trừ giảm giá.
- `G`: giảm giá được hai bên ký trong kỳ, biểu diễn là số dương để trừ.
- `R`: doanh thu thuần đã ghi nhận của kỳ.
- `I`: hóa đơn thuần của kỳ, bằng hóa đơn tăng trừ chứng từ giảm giá.
- `U`: số dư đã nghiệm thu chưa lập hóa đơn.
- `P`: phải thu.
- `T`: tiền đã thu và đã phân bổ cho hóa đơn trong phạm vi.
- `K`: chi phí thực tế của kỳ.

Với giả định của bài:

```text
Doanh thu mục tiêu của kỳ = A - G
Sai lệch ghi nhận          = R - (A - G)

U cuối kỳ = U đầu kỳ + R - I
P cuối kỳ = P đầu kỳ + I - T
Lãi gộp   = R - K
```

Đẳng thức của `U` áp dụng cho tình huống DV-07 vì không có thuế, ứng trước, hóa đơn trước khi đủ điều kiện ghi nhận hoặc các điều chỉnh khác. Nó là công thức đối chiếu, không phải quy tắc tài khoản áp dụng cho mọi dự án.

Nếu tình huống khác có doanh thu chưa thực hiện `D`, quan hệ rộng hơn trong mô hình đơn giản là:

```text
R = I + (U cuối - U đầu) - (D cuối - D đầu)
```

Phải giải thích riêng các nghiệp vụ ngoài phạm vi công thức, chẳng hạn xóa nợ, chênh lệch tỷ giá, tiền chưa phân bổ hoặc tái phân loại. Không dùng số dư `U` âm để che một khoản hóa đơn trước cần được phân loại riêng.

## 4. Dữ kiện thực hành DV-07

### 4.1. Hợp đồng và đối tượng

Hợp đồng **HD-07** của khách hàng **KH-07**, tiền tệ VND, bỏ qua thuế. Dự án **PS-07** có:

- **WBS-10:** tư vấn.
- **WBS-20:** triển khai, chỉ được nghiệm thu sau WBS-10.

Chỉ giờ **được duyệt và được khách nghiệm thu** mới tính phí, đơn giá **1.000.000 đồng/giờ**. Chi phí nội bộ là **400.000 đồng/giờ thực làm**, kể cả giờ phải sửa hồ sơ. Chi hộ được khách duyệt được thu lại đúng giá.

Trong bài, doanh thu phát sinh khi khách nghiệm thu; hóa đơn có thể lập sau. Chi phí ghi nhận tháng phát sinh, không vốn hóa. Tranh chấp giá không tự đảo nghiệm thu. Chỉ giảm doanh thu khi hai bên ký giảm giá.

### 4.2. Chứng từ cần dùng

| Ngày năm 2026 | Chứng từ | Dữ kiện dùng để đối chiếu |
|---|---|---|
| 25/06 | TS-10 | 12 giờ WBS-10, tất cả được duyệt |
| 26/06 | TS-20 | 8 giờ WBS-20, 5 giờ được duyệt, 3 giờ bị trả vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 là 600.000 được thu lại; chi phí nội bộ WBS-20 là 400.000 tự chịu |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20, không có giờ làm hoặc chi phí mới |
| 05/07 | AC-07, INV-20 | Khách nghiệm thu và lập hóa đơn 8 giờ WBS-20 |
| 08/07 | PAY-07 | Khách trả 18.600.000: thanh toán hết INV-10 và 6.000.000 của INV-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20; phần chưa trả còn lại vẫn là phải thu |

Đề nghị thêm 2 giờ chưa được duyệt không nằm trong bảng giờ, vì vậy không thêm vào số giờ, chi phí hay doanh thu của bài. Không đưa các giao dịch thử ngân sách hoặc hồ sơ sửa chữa bảo hành vào PS-07.

### 4.3. Nhiệm vụ trước khi xem phần tự đối chiếu

1. Tính giờ thực làm, giờ được duyệt và giờ khách nghiệm thu trong tháng 6. Giải thích vì sao ba số khác nhau.
2. Lập bảng doanh thu, hóa đơn thuần, chi phí và lãi gộp theo WBS cho tháng 6 và tháng 7.
3. Tính số dư đã nghiệm thu chưa lập hóa đơn và phải thu tại cuối mỗi tháng.
4. Chứng minh INV-10 không tạo thêm doanh thu tháng 7.
5. Xác định tác động của TS-20R và CM-07, mỗi chứng từ thuộc kỳ nào.
6. Nêu các kiểm tra khiến một bảng tổng dự án “đúng số” nhưng vẫn có thể sai theo WBS.

Dừng ở đây nếu bạn muốn tự giải. Các phần tiếp theo dùng làm đáp án và quy trình kiểm chứng.

## 5. Tự đối chiếu: kết quả theo WBS và kỳ

### 5.1. Đi từ số giờ đến điều kiện ghi nhận

Tháng 6 có:

```text
Giờ thực làm       = 12 + 8 = 20 giờ
Giờ được duyệt     = 12 + 5 = 17 giờ
Giờ được nghiệm thu          = 12 giờ WBS-10
```

Vì toàn bộ WBS-20 bị hoãn nghiệm thu, cả 5 giờ đã duyệt của WBS-20 cũng chưa tạo doanh thu tháng 6. Ba giờ bị trả vẫn là giờ đã làm, nên vẫn có chi phí tháng 6.

Ngày 04/07 chỉ thay đổi trạng thái duyệt của đúng 3 giờ cũ. Không phát sinh thêm 3 giờ, không ghi thêm 1,2 triệu chi phí. Ngày 05/07, khách nghiệm thu cả 8 giờ WBS-20, sau WBS-10 như điều kiện của bài.

### 5.2. Chi phí tháng 6

Đơn vị: triệu đồng.

| WBS | Chi phí giờ thực làm | Khoản khác | Tổng chi phí tháng 6 |
|---|---:|---:|---:|
| WBS-10 | 12 × 0,4 = 4,8 | Chi hộ 0,6 | 5,4 |
| WBS-20 | 8 × 0,4 = 3,2 | Nội bộ tự chịu 0,4 | 3,6 |
| **PS-07** | **8,0** | **1,0** | **9,0** |

Khoản chi hộ WBS-10 là chi phí 0,6 và doanh thu thu lại 0,6 trong mô hình của bài. Nó không phải 0,6 lãi. Khoản nội bộ 0,4 của WBS-20 không được thu lại nhưng vẫn nằm trong chi phí.

Không trì hoãn chi phí WBS-20 sang tháng 7 chỉ vì khách chưa nghiệm thu tháng 6.

### 5.3. Bảng phát sinh theo kỳ

Đơn vị: triệu đồng. Cột giảm giá là số dương để trừ; doanh thu và hóa đơn thuần đã trừ CM-07 đúng kỳ.

| Kỳ | WBS | Nghiệm thu mới | Giảm giá ký trong kỳ | Doanh thu thuần | Hóa đơn thuần | Chi phí | Lãi gộp |
|---|---|---:|---:|---:|---:|---:|---:|
| Tháng 6 | WBS-10 | 12,6 | 0 | 12,6 | 0 | 5,4 | 7,2 |
| Tháng 6 | WBS-20 | 0 | 0 | 0 | 0 | 3,6 | -3,6 |
| **Tháng 6** | **PS-07** | **12,6** | **0** | **12,6** | **0** | **9,0** | **3,6** |
| Tháng 7 | WBS-10 | 0 | 0 | 0 | 12,6 | 0 | 0 |
| Tháng 7 | WBS-20 | 8,0 | 0,5 | 7,5 | 7,5 | 0 | 7,5 |
| **Tháng 7** | **PS-07** | **8,0** | **0,5** | **7,5** | **20,1** | **0** | **7,5** |

Giải thích hai cột quan trọng:

- **Nghiệm thu tháng 7:** chỉ có 8 triệu mới từ AC-07. AC-06 không được đưa vào lần nữa.
- **Hóa đơn thuần tháng 7:** 12,6 từ INV-10 + 8 từ INV-20 − 0,5 từ CM-07 = 20,1 triệu.

Chênh lệch doanh thu và hóa đơn không phải lỗi tự thân. Tháng 6 doanh thu lớn hơn hóa đơn 12,6 triệu; tháng 7 hóa đơn lớn hơn doanh thu 12,6 triệu, đúng bằng khoản được chuyển tiếp từ tháng 6.

### 5.4. Bảng số dư và thu tiền

Đơn vị: triệu đồng.

| Ngày chốt | WBS | Đã nghiệm thu chưa lập hóa đơn cuối kỳ | Thu tiền trong kỳ | Phải thu cuối kỳ |
|---|---|---:|---:|---:|
| 30/06 | WBS-10 | 12,6 | 0 | 0 |
| 30/06 | WBS-20 | 0 | 0 | 0 |
| **30/06** | **PS-07** | **12,6** | **0** | **0** |
| 31/07 | WBS-10 | 0 | 12,6 | 0 |
| 31/07 | WBS-20 | 0 | 6,0 | 1,5 |
| **31/07** | **PS-07** | **0** | **18,6** | **1,5** |

Các kiểm tra chuyển kỳ:

```text
WBS-10, tháng 6:
U cuối = 0 + 12,6 - 0 = 12,6
P cuối = 0 + 0 - 0    = 0

WBS-10, tháng 7:
U cuối = 12,6 + 0 - 12,6 = 0
P cuối = 0 + 12,6 - 12,6 = 0

WBS-20, tháng 7:
U cuối = 0 + 7,5 - 7,5 = 0
P cuối = 0 + 7,5 - 6,0 = 1,5
```

Trước CM-07, INV-20 còn phải thu 2 triệu. Sau giảm giá 0,5 triệu, phải thu còn 1,5 triệu. Tranh chấp không làm 1,5 triệu biến mất và không tự chuyển khoản này thành chi phí hay giảm doanh thu.

Các khoản thu theo WBS được trình bày dựa trên phân bổ PAY-07 cho từng hóa đơn. Nếu dòng ngân hàng chỉ có KH-07 mà không mang WBS, phải truy qua chứng từ đối trừ và dòng hóa đơn; không tự gán toàn bộ 18,6 triệu cho một WBS.

### 5.5. Kết quả cả dự án

Đơn vị: triệu đồng.

| Đối tượng | Doanh thu thuần lũy kế | Hóa đơn thuần lũy kế | Chi phí lũy kế | Lãi gộp lũy kế |
|---|---:|---:|---:|---:|
| WBS-10 | 12,6 | 12,6 | 5,4 | 7,2 |
| WBS-20 | 7,5 | 7,5 | 3,6 | 3,9 |
| **PS-07** | **20,1** | **20,1** | **9,0** | **11,1** |

Đến cuối tháng 7, tổng thu tiền là 18,6 triệu, phải thu còn 1,5 triệu và đã nghiệm thu chưa lập hóa đơn bằng 0.

Có thể cộng doanh thu hoặc chi phí tháng 6 với tháng 7 để ra lũy kế. **Không cộng số dư cuối tháng 6 với số dư cuối tháng 7.** Số dư 12,6 triệu chưa lập hóa đơn tại 30/06 đã được chuyển đi khi INV-10 phát sinh, không còn là số dư tại 31/07.

## 6. Giải thích bằng bút toán mô phỏng

Các bút toán dưới đây mô tả **bản chất kinh tế của mô hình học tập**, không chỉ định mã tài khoản, transaction hay định khoản tự động của một hệ thống SAP cụ thể. Tài khoản “đã nghiệm thu chưa lập hóa đơn” là tên gọi trong mô phỏng.

### 6.1. Tại nghiệm thu WBS-10 ngày 30/06

```text
Nợ  Đã nghiệm thu chưa lập hóa đơn     12.600.000
Có  Doanh thu WBS-10                  12.600.000
Tham chiếu: AC-06; PS-07; WBS-10
```

Doanh thu 12 triệu tiền công và 0,6 triệu chi hộ đã đủ căn cứ theo giả định của bài. WBS-20 chưa có bút toán doanh thu.

Các chi phí tổng cộng 9 triệu thuộc tháng 6 được ghi theo chứng từ chi phí tương ứng, không lấy ngày hóa đơn bán hàng để quyết định kỳ chi phí.

### 6.2. Lập INV-10 ngày 02/07

```text
Nợ  Phải thu KH-07                    12.600.000
Có  Đã nghiệm thu chưa lập hóa đơn    12.600.000
Tham chiếu: INV-10 → AC-06; WBS-10
```

Bút toán mô phỏng này chuyển tài sản từ khoản chưa lập hóa đơn sang khoản phải thu. Tác động doanh thu mới của INV-10 là **0**.

Trong một hệ thống mà billing tự ghi vào tài khoản doanh thu, cần truy đầy đủ cơ chế đảo hoặc điều chỉnh phần đã ghi nhận trước đó để xác định tác động ròng. Không lấy riêng dòng Có doanh thu từ billing làm kết luận, cũng không tự sửa hoặc xóa dòng chuẩn để ép giống mô phỏng.

### 6.3. Nghiệm thu và lập INV-20 ngày 05/07

Vì hai sự kiện nằm cùng ngày và cùng kỳ, có thể trình bày tác động ròng:

```text
Nợ  Phải thu KH-07                     8.000.000
Có  Doanh thu WBS-20                   8.000.000
Tham chiếu: INV-20 → AC-07; WBS-20
```

Nếu mô phỏng thành hai bước qua khoản chưa lập hóa đơn, tổng ảnh hưởng phải giống nhau: tăng doanh thu 8 triệu, tăng phải thu 8 triệu và không còn số dư chưa lập hóa đơn cho phần này.

### 6.4. Thu tiền và giảm giá

```text
08/07, PAY-07:
Nợ  Tiền                             18.600.000
Có  Phải thu KH-07                    18.600.000
Phân bổ: INV-10 12.600.000; INV-20 6.000.000

12/07, CM-07:
Nợ  Giảm doanh thu WBS-20                500.000
Có  Phải thu KH-07                       500.000
Tham chiếu: CM-07 → INV-20
```

CM-07 thuộc tháng 7. Không quay lại giảm doanh thu WBS-10 tháng 6; không giảm doanh thu 2 triệu chỉ vì INV-20 có 2 triệu chưa thu trước giảm giá.

Kết thúc mô phỏng, kiểm tra đồng thời:

```text
Doanh thu lũy kế 20,1 = hóa đơn thuần lũy kế 20,1
Hóa đơn thuần 20,1   = tiền đã phân bổ 18,6 + phải thu 1,5
Doanh thu 20,1       = chi phí 9,0 + lãi gộp 11,1
```

Ba đẳng thức này là kiểm tra tổng. Vẫn phải kiểm tra WBS và chứng từ để phát hiện các sai lệch bù trừ nhau.

## 7. Quy trình kiểm chứng báo cáo theo vai trò

### Bước 1. Khóa các tham số và thời điểm lấy số

Ghi rõ phạm vi PS-07, hai WBS, tiền tệ, kỳ hạch toán, ledger và thời điểm trích dữ liệu. Với nguồn không cập nhật đồng thời, ghi riêng thời điểm của từng nguồn và tình trạng hoàn tất.

Một báo cáo chạy ngày 02/07 không mặc nhiên là “số tháng 7”. Nó có thể chứa cả dòng hạch toán tháng 6 được nạp muộn. Tiêu chí chọn kỳ phải dựa trên trường ngày/kỳ đã thống nhất.

### Bước 2. Kiểm tra ánh xạ dữ liệu chủ

Đối chiếu PS-07, WBS-10, WBS-20 với hợp đồng HD-07, khách KH-07 và các dòng bán hàng liên quan. Kiểm tra cấp billing element, đối tượng nhận chi phí, trạng thái và khả năng báo cáo chi tiết.

Danh sách các dòng thiếu WBS, sai WBS hoặc chỉ có WBS cha phải được giữ lại để xử lý. Không loại dòng thiếu khóa rồi báo tổng đã khớp.

### Bước 3. Đối chiếu giờ và nghiệm thu

Bộ phận dự án cung cấp TS-10, TS-20, TS-20R cùng trạng thái. Người chịu trách nhiệm nghiệm thu cung cấp AC-06 và AC-07.

Kiểm tra:

- Mỗi phần giờ được tính phí có căn cứ được duyệt và nghiệm thu.
- 3 giờ của TS-20R tham chiếu đúng giờ cũ, không thành dòng giờ mới.
- WBS-20 không được ghi nghiệm thu trước WBS-10.
- Chi hộ 0,6 triệu có bằng chứng khách chấp nhận thu lại.
- Chi phí tự chịu 0,4 triệu không bị đưa vào hóa đơn.

Kết quả tháng 6 phải thể hiện rõ: thực làm 20 giờ, được duyệt 17 giờ, đủ căn cứ doanh thu 12 giờ cộng chi hộ.

### Bước 4. Truy từ nghiệm thu đến doanh thu đã ghi sổ

Với AC-06, tìm dòng ghi nhận 12,6 triệu WBS-10 thuộc tháng 6. Với AC-07, tìm 8 triệu WBS-20 thuộc tháng 7 trước giảm giá. Sau đó tìm CM-07 giảm 0,5 triệu đúng WBS-20 và đúng kỳ.

Nếu dùng kết quả tính doanh thu nhưng chưa hạch toán, đánh dấu riêng. Không trình bày kết quả tính nháp như doanh thu FI đã ghi sổ.

### Bước 5. Truy hóa đơn đến chứng từ kế toán

Từ INV-10 và INV-20, kiểm tra biên bản tham chiếu, WBS, số tiền và ngày hạch toán của chứng từ kế toán liên quan. Kiểm tra trạng thái chuyển FI, hủy, thay thế và chứng từ giảm giá.

Billing request hoặc chứng từ đề nghị không được cộng vào hóa đơn thực tế cùng với hóa đơn cuối. Nếu một hóa đơn gom nhiều WBS, dùng chi tiết dòng và đối chiếu tổng phần phân bổ về tổng hóa đơn.

Riêng INV-10, kiểm tra hai việc độc lập:

1. Khoản phải thu tăng 12,6 triệu trong tháng 7.
2. Doanh thu tháng 7 tăng thêm từ phần đã ghi nhận tháng 6 bằng 0.

### Bước 6. Kiểm tra chi phí PS/CO ở mức dòng

Các line item report của PS cung cấp danh sách dựa trên chứng từ hạch toán, hỗ trợ truy chi phí và doanh thu thay vì chỉ xem tổng. [SAP Help: Line Item Reports](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/eff2d353ca9f4408e10000000a174cb4.html).

Trong môi trường có báo cáo phù hợp, mở chi tiết nguồn theo dự án, WBS, ngày/kỳ và loại giá trị đã chọn. Tên ứng dụng, transaction và trường lọc phải theo phiên bản được cấp; bài không giả định một màn hình duy nhất cho mọi hệ thống.

Đối chiếu 5,4 triệu WBS-10 và 3,6 triệu WBS-20 của tháng 6. Nếu chi phí được phân bổ hoặc quyết toán giữa các đối tượng, phân biệt dòng gốc, dòng chuyển và góc nhìn báo cáo. Không cộng chi phí tại WBS với cùng khoản đã chuyển sang đối tượng nhận như hai lần chi phí dự án.

### Bước 7. Kiểm tra công nợ và thanh toán

Bộ phận kế toán cung cấp dòng công nợ, chứng từ giảm giá và chi tiết phân bổ PAY-07. Tại 31/07:

- INV-10 được thanh toán hết.
- INV-20 có hóa đơn gốc 8 triệu, thanh toán 6 triệu, giảm giá 0,5 triệu, còn 1,5 triệu.
- Không còn khoản đã nghiệm thu chưa lập hóa đơn của PS-07.

Nếu hệ thống thể hiện giảm giá thành một open item riêng chưa đối trừ vào hóa đơn, phải giải thích cách cộng số dư khách hàng và liên kết đến INV-20. Không kết luận theo riêng số dư của một dòng mà bỏ sót chứng từ giảm giá liên quan.

### Bước 8. Đóng bảng đối chiếu và lập ngoại lệ

Bảng làm việc nên có ba lớp:

| Lớp | Nội dung | Câu hỏi kiểm soát |
|---|---|---|
| Chứng từ | Dòng giờ, nghiệm thu, hóa đơn, doanh thu, công nợ và liên kết | Có đủ, duy nhất và đúng WBS không? |
| WBS × kỳ | Giá trị phát sinh, số dư đầu/cuối, các chênh lệch | Có giải thích được từng chênh lệch không? |
| Dự án | Tổng PS-07 và đối chiếu về sổ kế toán | Có cộng trùng cấp cha/con hoặc bỏ sót ngoại lệ không? |

Mỗi ngoại lệ cần mã dòng, số tiền, kỳ, nguyên nhân, người xử lý và trạng thái. Phân biệt rõ “đúng do khác kỳ”, “thiếu dữ liệu”, “sai ánh xạ”, “ghi trùng” và “chưa đủ bằng chứng”. Một tổng tiền khớp chưa đủ để đánh dấu tất cả dòng là đạt.

## 8. Phép thử: khác kỳ hay thiếu dòng doanh thu?

Dùng **hai bản sao độc lập** của sổ dịch vụ, chỉ xét **PS-07, WBS-10, năm 2026**. Không cộng hai bản sao và không đưa WBS-20 vào phép thử.

Nguồn có:

- **REV-06/10:** doanh thu 12.600.000 theo AC-06, phát sinh và hạch toán ngày 30/06, ghi ở nguồn lúc **17:00**.
- **INV-10/10:** chuyển 12.600.000 từ khoản chưa lập hóa đơn sang phải thu, phát sinh và hạch toán ngày 02/07, ghi ở nguồn lúc **09:00**; doanh thu mới bằng **0**.
- Mỗi lượt lấy số chốt lúc **18:00 theo giờ Việt Nam**.
- Khóa đối chiếu gồm dự án, WBS, năm, chứng từ và dòng.

### 8.1. Kết quả mong đợi

| Bản sao | Lượt | Sự kiện | Dòng nguồn | Dòng ghi mới | Doanh thu tháng 6 tại đích |
|---|---|---|---:|---:|---:|
| Đủ | OK-1, 30/06 | Nạp REV-06/10 | 1 | 1 | 12.600.000 |
| Đủ | OK-2, 02/07 | Nạp INV-10/10 | 1 | 1 | 12.600.000 |
| Lỗi | ERR-1, 30/06 | Dừng trước khi ghi REV-06/10 | 1 | 0 | 0 |
| Lỗi | ERR-2, 02/07 | Chỉ nạp INV-10/10 | 1 | 1 | 0 |
| Lỗi | FIX-1, 03/07 | Nạp bù REV-06/10 | 1 | 1 | 12.600.000 |
| Lỗi | FIX-2, 03/07 | Đọc lại cùng khóa sau FIX-1 | 1 | 0 | 12.600.000 |

Cả hai bản sao có **hóa đơn tháng 6 bằng 0**. Chỉ tiêu này không đủ để phân biệt lỗi.

- **Bản đủ:** thiếu hóa đơn tháng 6 là chênh lệch thời gian hợp lệ. Dòng doanh thu tháng 6 có đủ, khoản chưa lập hóa đơn được chuyển khi xuất INV-10.
- **Bản lỗi:** thiếu một dòng ghi nhận doanh thu, dù hóa đơn tháng 7 đã nạp. Không được giải thích doanh thu tháng 6 bằng 0 là do “chưa có hóa đơn”.
- **FIX-1:** nạp bù dòng gốc, giữ đúng kỳ hạch toán tháng 6; ngày nạp 03/07 không biến nó thành doanh thu tháng 7.
- **FIX-2:** đọc lại cùng khóa không tạo thêm dòng và không tăng doanh thu lần nữa.

Đây là thử nghiệm nạp dữ liệu trong bản sao, không phải chỉ dẫn tự ý hạch toán lùi ngày trên SAP. Nếu cần sửa sổ thật khi kỳ đã khóa, phải theo quy trình được duyệt; không đổi ngày chứng từ chỉ để làm đẹp báo cáo.

### 8.2. Điều kiện đạt của phép thử

Tại mốc chốt 30/06, kiểm tra REV-06/10 vì INV-10 chưa phát sinh. Với báo cáo được đối chiếu sau lượt 02/07, kiểm tra đủ **hai khóa**:

```text
PS-07 | WBS-10 | 2026 | REV-06 | 10
PS-07 | WBS-10 | 2026 | INV-10 | 10
```

Mỗi khóa xuất hiện đúng một lần trong tập dữ liệu nghiệp vụ hợp lệ. Sau FIX-1 và FIX-2:

1. Doanh thu tháng 6 tại đích bằng 12.600.000.
2. Doanh thu của INV-10/10 bằng 0.
3. Không ghi trùng REV-06/10 sau khi đọc lại.
4. Dòng chuyển sang phải thu liên kết được về phần nghiệm thu AC-06.
5. Thời điểm chốt, số dòng đọc, số dòng ghi mới và ngoại lệ được lưu để kiểm tra.

Nếu chỉ nhìn tổng tháng 7, bạn có thể thấy hóa đơn đầy đủ và bỏ qua việc tháng 6 thiếu doanh thu. Vì vậy, kiểm tra tính đầy đủ phải theo cả **khóa chứng từ** và **kỳ gốc**, không chỉ theo tổng mới nhất.

## 9. Những sai lệch thường gặp và cách khoanh vùng

| Dấu hiệu | Nguyên nhân cần kiểm tra | Cách kiểm chứng |
|---|---|---|
| Doanh thu tháng 6 bằng 17,6 triệu | Lấy 17 giờ được duyệt cộng chi hộ thay cho nghiệm thu | AC-06 chỉ chấp nhận 12 giờ WBS-10 và 0,6 triệu |
| Doanh thu tháng 6 bằng 20,6 triệu | Ghi doanh thu theo toàn bộ 20 giờ thực làm | WBS-20 bị hoãn nghiệm thu; không ghi 8 triệu trong tháng 6 |
| Doanh thu tháng 6 bằng 0 dù AC-06 có đủ | Thiếu dòng ghi nhận, chọn sai kỳ hoặc chỉ lấy hóa đơn | Truy REV-06/10, kiểm tra posting date và lịch nạp |
| Doanh thu tháng 7 bằng 20,1 triệu | Dùng hóa đơn thuần làm doanh thu, ghi lại INV-10 | Đối chiếu chuyển khoản 12,6 triệu đã ghi tháng 6; tháng 7 đúng là 7,5 triệu |
| Doanh thu cả dự án bằng 32,7 triệu | Cộng 12,6 tháng 6 và toàn bộ 20,1 hóa đơn tháng 7 | Truy doanh thu mới của INV-10; phải bằng 0 |
| Doanh thu lũy kế 20,6 và phải thu 2 triệu | Bỏ sót CM-07 | Truy giảm giá 0,5 triệu ngày 12/07, WBS-20 |
| Chi phí tổng 10,2 triệu | Tính thêm 3 giờ khi duyệt TS-20R | Liên kết TS-20R với TS-20; không có giờ hoặc chi phí mới |
| Tổng PS-07 đúng nhưng WBS sai | Chuyển nhầm dòng giữa WBS-10 và WBS-20 | So từng dòng, không chỉ so tổng dự án |
| Số tiền tăng sau khi nối các nguồn | Quan hệ nhiều-nhiều làm nhân dòng | Kiểm tra số dòng và tổng tiền trước/sau nối |
| Khoản phải thu còn mở bị xóa khỏi báo cáo | Nhầm tranh chấp hoặc hoàn thành kỹ thuật với tất toán | Giữ số dư 1,5 triệu, truy riêng trạng thái công nợ |
| Tổng theo cây WBS lớn hơn tổng chứng từ | Cộng cả WBS cha và giá trị đã tổng hợp từ con | Chọn một mức tổng hợp nhất quán, truy dòng gốc |

Không sửa số liệu nguồn chỉ vì một báo cáo không cân. Trước tiên kiểm tra bộ lọc, dấu, thời điểm cập nhật, phạm vi ledger, cấp WBS và mối liên kết chứng từ. Nếu lỗi nằm ở báo cáo, sửa phép lấy số; nếu lỗi là chứng từ nghiệp vụ, xử lý qua quy trình có thẩm quyền.

## 10. Checklist trước khi phát hành báo cáo

### Phạm vi và tính đầy đủ

- [ ] Đúng PS-07, WBS-10, WBS-20, năm 2026 và kỳ hạch toán đã thống nhất.
- [ ] Đúng VND; quy đổi sang triệu đồng chỉ khi trình bày.
- [ ] Các nguồn đã có mốc chốt; dữ liệu đến muộn được nhận diện.
- [ ] Không trộn plan, budget, commitment hoặc các ca thử độc lập.
- [ ] Có danh sách dòng thiếu khóa và chứng từ chưa ánh xạ.
- [ ] Không cộng cha/con hoặc nhân bản tiền khi nối bảng.

### Nghiệm thu và doanh thu

- [ ] Tháng 6: 20 giờ làm, 17 giờ duyệt, chỉ 12 giờ đủ điều kiện doanh thu.
- [ ] AC-06 tạo 12,6 triệu doanh thu WBS-10 tháng 6.
- [ ] AC-07 tạo 8 triệu trước giảm giá ở WBS-20 tháng 7.
- [ ] TS-20R không tạo giờ làm hoặc chi phí mới.
- [ ] CM-07 giảm 0,5 triệu đúng WBS-20, tháng 7.
- [ ] INV-10 không tạo thêm 12,6 triệu doanh thu tháng 7.

### Hóa đơn, số dư và kết quả

- [ ] Tháng 6: doanh thu 12,6; hóa đơn 0; chi phí 9; lãi gộp 3,6.
- [ ] Tháng 7: doanh thu 7,5; hóa đơn thuần 20,1; chi phí 0; lãi gộp 7,5.
- [ ] Số dư chưa lập hóa đơn cuối tháng 6 là 12,6 và cuối tháng 7 là 0.
- [ ] PAY-07 phân bổ 12,6 cho INV-10 và 6 cho INV-20.
- [ ] Cuối tháng 7 còn phải thu 1,5 triệu, không tự xóa vì tranh chấp.
- [ ] Cả dự án: doanh thu 20,1; chi phí 9; lãi gộp 11,1.
- [ ] Các số dư cuối kỳ không bị cộng dồn qua các tháng.
- [ ] Chênh lệch theo từng WBS được giải thích bằng dòng chứng từ, không chỉ bằng lời mô tả.

**Kết luận:** đối chiếu đạt không phải là làm cho mọi cột bằng nhau. Một báo cáo đạt phải chứng minh được phần nghiệm thu nào tạo doanh thu, phần nào đã lập hóa đơn, phần nào còn chưa lập hóa đơn hoặc chưa thu tiền, và tất cả đều nằm đúng WBS, đúng kỳ, không thiếu hoặc trùng dòng.

