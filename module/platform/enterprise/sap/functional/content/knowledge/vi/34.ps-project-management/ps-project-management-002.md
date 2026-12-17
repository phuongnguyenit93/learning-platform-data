# Phân biệt phần tử WBS dùng lập kế hoạch, tập hợp chi phí và lập hóa đơn

## Mục tiêu bài học

Trong SAP Functional, thiết kế WBS phải giúp người dùng theo dõi được công việc, nơi phát sinh chi phí và phần doanh thu tương ứng. Sau bài này, bạn có thể:

- Giải thích ba chỉ báo nghiệp vụ: **Planning element**, **Account assignment element** và **Billing element**.
- Chọn vai trò của WBS theo nhu cầu lập kế hoạch, mua hàng, tập hợp chi phí và bán dịch vụ.
- Phân biệt số ghi trực tiếp trên WBS với số tổng hợp theo cây dự án.
- Kiểm chứng cấu hình bằng chứng từ và số liệu thay vì chỉ nhìn các ô được chọn.

Bài tập dùng dự án dịch vụ **PS-07**, với WBS-10 cho tư vấn và WBS-20 cho triển khai. Các thử nghiệm chỉ thực hiện trên bản sao hoặc môi trường đào tạo, không thao tác trên dự án vận hành.

## 1. Ba câu hỏi khi thiết kế một WBS

WBS, viết tắt của *Work Breakdown Structure*, chia dự án thành các phần công việc có thể quản lý. Cấu trúc công việc và cách nhận dữ liệu tài chính cần được thiết kế cùng nhau.

| Câu hỏi nghiệp vụ | Chỉ báo cần xem | Ý nghĩa cốt lõi |
|---|---|---|
| Cần lập kế hoạch chi phí ở đâu? | Planning element | Xác định WBS dùng cho kế hoạch chi phí. |
| Chứng từ thực tế và cam kết được gán vào đâu? | Account assignment element | Xác định WBS có thể nhận chi phí thực tế và cam kết. |
| Cần lập kế hoạch hoặc ghi nhận doanh thu trên WBS nào? | Billing element | Xác định WBS phục vụ quản lý doanh thu của dự án. |

SAP mô tả ba vai trò này bằng các *operative indicators* trên dữ liệu WBS. Một WBS có thể mang nhiều vai trò; đây không phải ba loại dự án loại trừ nhau. Ví dụ, một gói tư vấn có thể vừa được lập kế hoạch, vừa nhận chi phí thực tế, vừa theo dõi doanh thu. [SAP Learning: Creating a Work Breakdown Structure](https://learning.sap.com/courses/exploring-logistics-projects-in-sap-s-4hana/creating-a-work-breakdown-structure-wbs--2).

Trong bài, ký hiệu **P**, **A**, **B** lần lượt đại diện cho ba chỉ báo trên. Đây là ký hiệu trình bày, không phải mã trạng thái SAP.

### 1.1. Planning element: nơi lập kế hoạch chi phí

Chọn vai trò này khi cần giữ số dự kiến cho một phần công việc, chẳng hạn công tư vấn, công triển khai hoặc dịch vụ thuê ngoài.

Bản kế hoạch phải có ý nghĩa rõ ràng:

- Đơn vị là giờ, đồng hay triệu đồng.
- Kỳ và phiên bản kế hoạch nào được sử dụng.
- Chi phí được nhập trực tiếp tại WBS hay được lập trên đối tượng liên quan.
- Số ở cấp trên là tổng hợp từ cấp dưới hay số kế hoạch riêng.

**Chi phí kế hoạch không phải ngân sách được phê duyệt.** Có kế hoạch chưa đủ để kết luận kiểm soát ngân sách đã hoạt động.

Trong PS cổ điển, cấu hình có thể cho phép lập kế hoạch ở tất cả WBS hoặc chỉ ở những WBS được xác định cho mục đích này. Vì vậy, trước khi thử một WBS không có P, phải kiểm tra quy tắc cấu hình đang áp dụng. [SAP Help: Basic Data, Operative Indicators](https://help.sap.com/docs/SAP_ERP_SPV/01032ef9a74b4326998a66f9c408d6d2/e272bb53707db44ce10000000a174cb4.html).

### 1.2. Account assignment element: nơi tập hợp chi phí và cam kết

Vai trò A cần được kiểm tra khi người dùng gán chi phí hoặc cam kết vào WBS, ví dụ trên chứng từ mua dịch vụ. Chỉ có P không thay thế điều kiện account assignment.

SAP quy định WBS nhận chi phí thực tế và cam kết phải là account assignment element; các đối tượng được gán chi phí và cam kết trong dự án cũng cần liên kết tới WBS đáp ứng điều kiện này. Khả năng đổi chỉ báo còn phụ thuộc trạng thái hệ thống. [SAP Help: Basic Data](https://help.sap.com/docs/SAP_ERP_SPV/01032ef9a74b4326998a66f9c408d6d2/e272bb53707db44ce10000000a174cb4.html).

Khi kiểm chứng, phân biệt hai đường đi:

1. **Ghi trực tiếp vào WBS:** dòng chứng từ chỉ ra WBS nhận chi phí.
2. **Ghi vào đối tượng khác trong dự án:** chi phí ở network, activity hoặc order rồi xuất hiện trong báo cáo theo cấu trúc.

Trong đường đi thứ hai, phải giữ dấu vết đối tượng nhận ban đầu và cách báo cáo tổng hợp. Không đổi tên số tổng hợp thành “bút toán trực tiếp vào WBS”.

Chi phí không được thu lại vẫn phải được phân loại đúng nơi phát sinh. Nếu WBS-20 chịu một khoản nội bộ, việc khách không thanh toán khoản đó không phải lý do chuyển nó sang WBS-10 hoặc bỏ khỏi chi phí dự án.

### 1.3. Billing element: nơi quản lý doanh thu, không phải lệnh xuất hóa đơn

Tên gọi “phần tử lập hóa đơn” dễ gây hiểu nhầm. Chỉ báo B cho biết vai trò doanh thu của WBS. Việc xuất hóa đơn còn cần dữ liệu và điều kiện của quy trình bán hàng.

Trong luồng tích hợp được minh họa bởi SAP Learning, sales order item được gán vào WBS có chỉ báo billing element để xử lý và phân tích doanh thu dự án. [SAP Learning: Performing Sales Pricing and Creating a Sales Order](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-sales-pricing-and-creating-a-sales-order).

Cần kiểm tra riêng:

- Khách hàng, hợp đồng và dòng dịch vụ được liên kết với WBS nào.
- Giá, đơn vị tính và phạm vi dịch vụ được thu tiền.
- Điều kiện nghiệm thu, chặn hóa đơn và phê duyệt.
- Cách tạo đề nghị lập hóa đơn, hóa đơn và chứng từ giảm giá.
- Giải pháp ghi nhận doanh thu và cách chuyển số đã nghiệm thu chưa lập hóa đơn sang phải thu.

Đánh dấu B không tự làm cho mọi chi phí trở thành khoản được tính phí; cũng không tự chứng minh khách đã nghiệm thu.

## 2. Cấu trúc WBS và vai trò tài chính là hai quyết định liên quan

### 2.1. Thiết kế kiểm thử cho PS-07

Sử dụng cấu trúc tối giản sau:

```text
PS-07 · Dự án dịch vụ
├── WBS-10 · Tư vấn      [P, A, B]
└── WBS-20 · Triển khai  [P, A, B]
```

PS-07 trong sơ đồ là định danh dự án, không phải một WBS thứ ba. Ma trận P/A/B là **phương án thiết kế của bài thực hành**, cần được kiểm tra khả năng hỗ trợ trên hệ thống đào tạo trước khi dùng.

| Phần tử | Vì sao có P? | Vì sao có A? | Vì sao có B? |
|---|---|---|---|
| WBS-10 | Dự kiến chi phí tư vấn | Nhận công tư vấn và chi hộ | Theo dõi doanh thu tư vấn cùng khoản chi hộ thu lại |
| WBS-20 | Dự kiến chi phí triển khai | Nhận công triển khai và chi phí nội bộ tự chịu | Theo dõi doanh thu triển khai và khoản giảm giá liên quan |

Để kiểm thử việc tách phạm vi, đề xuất một dòng bán hàng tương ứng với tư vấn và một dòng tương ứng với triển khai. Đây là thiết kế minh họa cho bài, không khẳng định hợp đồng HD-07 đã có sẵn các dòng SAP đó.

Tách B ở hai WBS giúp người học đối chiếu phạm vi nghiệm thu và doanh thu từng gói. Nếu dùng một billing element chung ở cấp cao hơn, phải xác định cách giữ chi tiết để vẫn giải thích được kết quả WBS-10 và WBS-20.

### 2.2. Không nhầm quan hệ cha con với thứ tự nghiệm thu

Điều kiện “WBS-20 chỉ được nghiệm thu sau WBS-10” là quy tắc nghiệp vụ. Đặt hai WBS trong cây hoặc chọn B không tự thực thi quy tắc đó.

Trong thiết kế kiểm thử, cần một điểm kiểm soát riêng:

- Trước khi chấp nhận triển khai, xác minh nghiệm thu tư vấn đã hoàn tất.
- Nếu chưa đủ điều kiện, giữ bước nghiệm thu hoặc bước lập hóa đơn tương ứng ở trạng thái chờ.
- Lưu người duyệt, thời điểm và chứng từ chứng minh.

Nếu hệ thống đào tạo không có workflow phù hợp, dùng bảng kiểm phê duyệt ngoài hệ thống và ghi rõ đây là kiểm soát thủ công mô phỏng. Không mô tả một bước thủ công thành chức năng SAP tự động.

### 2.3. Đọc số tổng hợp mà không cộng trùng

Giả sử báo cáo hiển thị:

- Chi phí WBS-10: 5,4 triệu.
- Chi phí WBS-20: 3,6 triệu.
- Tổng dự án: 9 triệu.

Tổng dự án đã bao gồm hai WBS. Không lấy 9 + 5,4 + 3,6 để tính chi phí.

Trước khi xuất số liệu, ghi rõ báo cáo lấy:

- Giá trị trực tiếp hay giá trị cộng theo cấu trúc.
- Chi phí thực tế, kế hoạch hay cam kết.
- Kỳ hạch toán và phiên bản kế hoạch nào.
- Chỉ WBS hay bao gồm cả đối tượng được gán bên dưới.

Trong quy trình resource-related billing được SAP mô tả, billing hierarchy còn có thể bao gồm các đối tượng bên dưới billing element. Vì thế, đọc riêng một dòng chi phí trên WBS chưa đủ để xác định toàn bộ nguồn lập hóa đơn. [SAP Help: Billing Objects, Customer projects](https://help.sap.com/docs/SAP_ERP_SPV/b694e51cbe4c488d8c39a672dbbb6e37/d570b6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.06.35).

## 3. Từ dữ liệu chủ đến chứng từ: cần kiểm chứng những gì?

Bài này tập trung vào khái niệm PS và các chỉ báo, không áp đặt một giao diện chung cho mọi phiên bản SAP. Project Builder có thể được dùng trong môi trường PS phù hợp; tên màn hình và khả năng chỉnh sửa cần đối chiếu với phiên bản triển khai. Không suy rộng hướng dẫn của PS cổ điển sang mọi ứng dụng dự án trên SAP S/4HANA Cloud.

### Bước 1. Lập ma trận thiết kế trước khi nhập chứng từ

Với từng WBS, ghi:

| Nhóm thông tin | Nội dung cần chốt |
|---|---|
| Cấu trúc | Dự án, WBS, phần công việc và quan hệ với WBS khác |
| Tổ chức | Company code, controlling area liên quan, người chịu trách nhiệm |
| Vai trò | P/A/B dự kiến và lý do |
| Chi phí | Nhận trực tiếp hay qua đối tượng khác; loại chi phí cần theo dõi |
| Doanh thu | Dòng bán hàng, phạm vi nghiệm thu, phương pháp lập hóa đơn |
| Kiểm soát | Trạng thái, quyền, phê duyệt, chặn và điểm đối chiếu |

Không chọn tất cả chỉ báo chỉ để vượt một thông báo lỗi. Phải xác định chứng từ đang muốn thực hiện nghiệp vụ gì và WBS đó có phải đúng nơi nhận dữ liệu hay không.

### Bước 2. Kiểm tra dữ liệu chủ và trạng thái

Đọc P/A/B trên đúng WBS; kiểm tra dữ liệu tổ chức, trạng thái và quyền sử dụng. Một WBS có A vẫn có thể bị chặn bởi trạng thái hoặc kiểm soát khác. Ngược lại, đổi trạng thái không bổ sung vai trò tài chính còn thiếu.

Nếu WBS đã có giao dịch, không tùy tiện xóa chỉ báo hoặc đổi cấu trúc để sửa số liệu. Ghi nhận vấn đề và thiết kế cách sửa trên bản sao trước.

### Bước 3. Chạy kiểm thử dương và âm

| Phép thử trên bản sao | Bằng chứng cần thu | Cách kết luận |
|---|---|---|
| Lập kế hoạch trên WBS dự kiến có P | Giá trị, kỳ, phiên bản, WBS | Kế hoạch ở đúng gói công việc; không nhầm với thực tế |
| Thử lập kế hoạch khi không có P | Cấu hình cho phép lập kế hoạch và thông báo thực tế | Đánh giá theo cấu hình hiện hành, không giả định luôn bị chặn |
| Gán một chứng từ chi phí vào WBS có A | Dòng chứng từ và đối tượng nhận | Có đúng WBS và đúng chi phí không? |
| Thử gán chi phí vào WBS không có A | Kết quả kiểm tra và thông báo | Xác minh điều kiện account assignment; không chuyển tùy tiện sang WBS khác |
| Liên kết dòng bán hàng tới WBS dự kiến có B | Dòng bán hàng, WBS liên kết, kết quả kiểm tra | Doanh thu sẽ được theo dõi đúng phạm vi không? |
| Giữ WBS-20 chưa nghiệm thu | Hồ sơ duyệt và điểm chặn đang dùng | Chưa được đưa dịch vụ triển khai vào hóa đơn |
| Duyệt bổ sung giờ cũ | Tham chiếu bảng giờ ban đầu | Không sinh thêm giờ thực làm hoặc chi phí lần hai |

Trong phép thử âm, chỉ thay một điều kiện mỗi lần và lưu trạng thái ban đầu. Không cần tự đặt mã lỗi SAP; báo cáo đúng thông báo hệ thống đã quan sát.

### Bước 4. Đối chiếu xuyên phân hệ

Theo dõi tối thiểu các khóa sau:

```text
Dự án → WBS → Chứng từ nguồn / dòng
      → Đối tượng nhận chi phí
      → Chứng từ tài chính / kỳ hạch toán
      → Dòng bán hàng → Nghiệm thu → Hóa đơn / giảm giá
```

Nếu một khoản đi qua nhiều đối tượng, thêm bảng liên kết thay vì bỏ mất khóa gốc. Đối chiếu số tiền, đối tượng và kỳ; tổng tiền đúng nhưng sai WBS vẫn là sai dữ liệu.

## 4. Thực hành DV-07: phân vai WBS và kiểm tra kết quả

### 4.1. Đề bài

Hợp đồng **HD-07** của **KH-07** dùng VND, bỏ qua thuế. Dự án PS-07 gồm WBS-10 tư vấn và WBS-20 triển khai. Báo giá BG-07 dự kiến 20 giờ.

Quy tắc học tập:

- Chỉ giờ được duyệt **và** được khách nghiệm thu mới được tính phí.
- Giá bán 1.000.000 đồng/giờ; chi phí nội bộ 400.000 đồng/giờ thực làm.
- Giờ đã thực làm vẫn có chi phí dù hồ sơ bị trả về.
- Chi hộ được khách duyệt thu lại đúng giá.
- Doanh thu phát sinh khi khách nghiệm thu; hóa đơn có thể lập sau.
- Chi phí thuộc tháng phát sinh, không vốn hóa.
- Tranh chấp chưa có thỏa thuận giảm giá không tự đảo nghiệm thu.
- Chốt tháng theo giờ Việt Nam.

Các quy tắc trên dùng để mô phỏng đối chiếu, không phải chính sách kế toán bắt buộc hay hành vi mặc định của SAP.

| Ngày năm 2026 | Chứng từ | Dữ kiện dùng trong bài |
|---|---|---|
| 25/06 | TS-10 | 12 giờ WBS-10, tất cả được duyệt |
| 26/06 | TS-20 | 8 giờ WBS-20, 5 giờ được duyệt, 3 giờ bị trả vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 là 600.000 được thu lại; chi phí nội bộ WBS-20 là 400.000 tự chịu |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20; không phát sinh giờ làm hoặc chi phí mới |
| 05/07 | AC-07, INV-20 | Nghiệm thu và lập hóa đơn 8 giờ WBS-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20 |

Không đưa đề nghị thêm 2 giờ chưa được duyệt vào bảng giờ. Không đưa giao dịch thử ngân sách hoặc hồ sơ sửa chữa bảo hành vào bài này.

**Yêu cầu thực hành**

1. Giải thích vì sao cả hai WBS được đề xuất có P/A/B, thay vì coi WBS-10 là “lập kế hoạch” và WBS-20 là “chi phí”.
2. Lập bảng chi phí từng WBS trong tháng 6. Xử lý 3 giờ hồ sơ bị trả như thế nào?
3. Xác định số giờ được tính phí tháng 6, dù tổng số giờ được duyệt là 17.
4. Xác định doanh thu từng WBS theo tháng 6 và tháng 7, sau giảm giá.
5. Giải thích INV-10 có làm tăng doanh thu tháng 7 thêm 12,6 triệu không.
6. Nêu bằng chứng cần có nếu bảng chi phí đúng tổng 9 triệu nhưng tất cả bị gán vào WBS-10.

Dừng tại đây để tự làm trước khi xem đáp án.

### 4.2. Tự đối chiếu: vai trò và chi phí

Hai WBS là hai gói công việc. Mỗi gói đều có nhu cầu dự kiến chi phí, tập hợp chi phí thực tế và theo dõi doanh thu. Ba vai trò được áp dụng cho từng WBS theo nhu cầu, không chia thành ba giai đoạn nối tiếp.

Đơn vị bảng dưới: triệu đồng.

| WBS | Chi phí giờ thực làm | Chi phí khác | Tổng chi phí tháng 6 |
|---|---:|---:|---:|
| WBS-10 | 12 × 0,4 = 4,8 | 0,6 chi hộ | 5,4 |
| WBS-20 | 8 × 0,4 = 3,2 | 0,4 tự chịu | 3,6 |
| Tổng | 8,0 | 1,0 | 9,0 |

Ba giờ bị trả là giờ đã làm. TS-20R chỉ hoàn thiện phê duyệt của cùng giờ cũ; không tạo thêm 3 × 0,4 = 1,2 triệu chi phí tháng 7.

Nếu cơ chế chuyển bảng giờ của hệ thống chỉ ghi chi phí sau phê duyệt, bài mô phỏng vẫn cần phản ánh đầy đủ chi phí tháng 6 theo giả định đã cho. Có thể dùng một bảng sổ phụ hoặc bút toán điều chỉnh thử nghiệm được cho phép; phải ghi rõ phương pháp và tránh ghi trùng khi giờ được chuyển sau đó. Không khẳng định chỉ báo A tự giải quyết khác biệt thời điểm này.

### 4.3. Tự đối chiếu: doanh thu và hóa đơn

Ngày 30/06 có 17 giờ được duyệt, nhưng chỉ 12 giờ của WBS-10 được khách nghiệm thu. Năm giờ đã duyệt của WBS-20 vẫn chưa đủ điều kiện tính phí trong tháng 6.

| WBS | Doanh thu tháng 6 | Doanh thu tháng 7 sau giảm | Doanh thu toàn dự án | Chi phí | Lãi gộp |
|---|---:|---:|---:|---:|---:|
| WBS-10 | 12,6 | 0 | 12,6 | 5,4 | 7,2 |
| WBS-20 | 0 | 8,0 − 0,5 = 7,5 | 7,5 | 3,6 | 3,9 |
| Tổng | 12,6 | 7,5 | 20,1 | 9,0 | 11,1 |

Chi hộ 0,6 triệu vừa là chi phí vừa được thu lại đúng giá theo quy ước bài. Khoản 0,4 triệu tự chịu ở WBS-20 chỉ là chi phí, không tự trở thành doanh thu.

Cầu nối giữa nghiệm thu và hóa đơn của WBS-10:

| Thời điểm | Tác động theo quy ước mô phỏng |
|---|---|
| 30/06, AC-06 | Ghi doanh thu 12,6 triệu và khoản đã nghiệm thu chưa lập hóa đơn |
| 02/07, INV-10 | Chuyển 12,6 triệu từ khoản chưa lập hóa đơn sang phải thu; không ghi doanh thu lần hai |

Hóa đơn thuần tháng 6 bằng 0; hóa đơn thuần tháng 7 bằng 12,6 + 8 − 0,5 = **20,1 triệu**. Chênh lệch doanh thu với hóa đơn theo tháng là khác thời điểm, không phải bằng chứng tự động rằng chọn sai B.

Để mô phỏng trong hệ thống không có giải pháp ghi nhận doanh thu phù hợp, có thể dùng sổ dịch vụ đối chiếu tách biệt, với khóa dự án, WBS, chứng từ và dòng. Ghi rõ số nào là mô phỏng, số nào là chứng từ SAP. Nếu chọn mô phỏng bằng bút toán, phải thiết kế bút toán chuyển khi lập hóa đơn để không nhân đôi doanh thu. Không coi việc chọn B là phương pháp ghi nhận doanh thu.

CM-07 phải liên kết được với INV-20 và WBS-20. Không giảm doanh thu tư vấn chỉ vì hóa đơn tư vấn được lập trước.

### 4.4. Tổng đúng nhưng sai WBS vẫn phải sửa

Nếu tất cả 9 triệu chi phí bị đưa vào WBS-10:

- Lãi gộp WBS-10 bị thấp hơn thực tế 3,6 triệu.
- WBS-20 có vẻ không có chi phí dù thực tế chịu 3,6 triệu.
- Tổng lãi gộp dự án có thể vẫn đúng, che khuất lỗi phân bổ.

Cần truy TS-20, EX-07, dòng chi phí và đối tượng nhận ban đầu. Nếu báo cáo phân bổ qua đối tượng trung gian, kiểm tra cả quy tắc và khóa liên kết. Cách sửa phải giữ dấu vết chứng từ; không sửa riêng bảng tổng hợp rồi kết luận dữ liệu nguồn đã đúng.

## 5. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu và kiểm tra đúng |
|---|---|
| “Một WBS chỉ được chọn một trong P/A/B” | Xác định từng nhu cầu; một WBS có thể có nhiều vai trò |
| “Có P thì nhận được chi phí thực tế” | Kiểm tra A cùng trạng thái và điều kiện ghi sổ |
| “Có A thì mọi khoản được tính phí cho khách” | Tính phí còn phụ thuộc hợp đồng, phê duyệt và nghiệm thu |
| “Có B là xuất được hóa đơn ngay” | Kiểm tra luồng bán hàng, phạm vi nghiệm thu và điểm chặn |
| “WBS cha có số tiền nên chắc có bút toán trực tiếp” | Kiểm tra chế độ tổng hợp và dòng chứng từ |
| “Duyệt lại giờ là thêm chi phí” | Phân biệt thay đổi hồ sơ của giờ cũ với giờ làm mới |
| “Không có hóa đơn tháng 6 thì không có doanh thu tháng 6” | Đối chiếu quy tắc ghi nhận và khoản chưa lập hóa đơn |
| “Tổng dự án đúng là đủ” | Đối chiếu thêm WBS, chứng từ, dòng và kỳ |

## 6. Checklist hoàn thành

- [ ] Mỗi WBS có lý do rõ ràng cho P/A/B được chọn.
- [ ] Phân biệt dự án, WBS và đối tượng nhận chi phí khác.
- [ ] Biết số nào được ghi trực tiếp, số nào đã cộng theo cây.
- [ ] Kiểm tra cấu hình lập kế hoạch trước khi kết luận về P.
- [ ] Chi phí và cam kết được truy về đúng đối tượng.
- [ ] Liên kết bán hàng và điều kiện nghiệm thu không chỉ dựa vào B.
- [ ] TS-20R không làm tăng giờ thực làm hay chi phí.
- [ ] INV-10 không ghi thêm doanh thu đã ghi nhận tháng 6.
- [ ] Giảm giá của INV-20 thuộc đúng WBS-20.
- [ ] Báo cáo giải thích được cả tổng dự án lẫn lãi gộp từng WBS.
- [ ] Mọi phương pháp mô phỏng, phiên bản SAP và kiểm soát thủ công đều được ghi rõ.

**Điểm cần nhớ:** chọn chỉ báo đúng mới xác định được vai trò của WBS. Kết luận quy trình đúng phải dựa thêm vào dữ liệu chủ, điều kiện nghiệp vụ, chứng từ nguồn và kết quả đối chiếu.
