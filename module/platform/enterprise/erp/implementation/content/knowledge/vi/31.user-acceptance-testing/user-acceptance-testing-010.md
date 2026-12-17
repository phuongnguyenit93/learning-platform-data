# Nghiệm thu khoản truy lĩnh qua hai kỳ bằng bảng công, tệp chi và xác nhận của nhân sự cùng kế toán

## 1. Mục tiêu nghiệm thu người dùng

Khoản truy lĩnh tiền lương thường phát sinh sau khi kỳ lương gốc đã được tính, duyệt và khóa. Một phiếu làm thêm bị bỏ sót có thể được xác nhận ở kỳ sau, nhưng chi phí vẫn phải được phân bổ theo ngày làm việc gốc. Doanh nghiệp cần trả phần chênh lệch đúng một lần, giữ nguyên bảng lương đã khóa, đối chiếu tệp chi với giao dịch ngân hàng và chứng minh rằng nhân sự cùng kế toán đã chấp nhận kết quả.

**Nghiệm thu người dùng (User Acceptance Testing – UAT)** là hoạt động để người dùng nghiệp vụ xác nhận hệ thống và quy trình đáp ứng yêu cầu thực tế, dữ liệu đúng, quyền đúng, kết quả tài chính đúng và có thể vận hành. Với truy lĩnh qua hai kỳ, UAT phải chứng minh toàn bộ chuỗi từ bảng công gốc, quyết định phân công, xác nhận OT, tính khoản chênh lệch, ghi sổ, phát hành tệp chi, nhận bằng chứng thanh toán đến báo cáo theo kỳ.

UAT không kết thúc khi màn hình payroll hiển thị một con số đúng. Người dùng cần kiểm tra nguồn dữ liệu, phê duyệt, cost center, kỳ ghi sổ, khoản phải trả, tạm ứng, payment file, bank evidence, quyền truy cập và báo cáo. Nếu một phần đúng nhưng phần khác sai — ví dụ tiền đúng nhưng chi phí bị chuyển từ CC-A sang CC-B — kết quả vẫn chưa đạt.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — UAT cần có sự tham gia của HR, quản lý trực tiếp, payroll, kế toán, treasury, IAM/operations và người sở hữu báo cáo. Mỗi bên xác nhận phần thuộc trách nhiệm của mình bằng chứng từ và kết quả có thể truy vết.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập kế hoạch UAT cho khoản truy lĩnh phát sinh sau khi bảng lương gốc đã khóa.
2. Kiểm tra quyết định điều chuyển, ngày hiệu lực và cost center theo ngày làm việc.
3. Đối chiếu bảng công, OT, bảng lương, tạm ứng và khoản phải trả.
4. Xác nhận khoản truy lĩnh chỉ tạo phần chênh lệch và không sửa bảng lương gốc.
5. Kiểm tra payment file, bank evidence và chống ghi nhận giao dịch lặp.
6. Phân biệt chi phí theo kỳ ghi sổ với chi phí theo tháng làm việc.
7. Kiểm tra quyền phê duyệt, quyền truy cập và bảo mật báo cáo lương.
8. Thu thập bằng chứng, xử lý defect và ký nghiệm thu theo vai trò.

## 2. UAT khác gì SIT và kiểm thử payroll nội bộ?

SIT xác nhận các hệ thống trao đổi dữ liệu và xử lý đúng theo thiết kế. Kiểm thử payroll nội bộ có thể xác nhận công thức tính. UAT yêu cầu người dùng nghiệp vụ xác nhận quy trình và kết quả có thể chấp nhận trong thực tế.

| Hoạt động | Câu hỏi chính | Ví dụ trong HR-07 |
|---|---|---|
| Unit/configuration test | Công thức hoặc cấu hình có chạy đúng? | 2 giờ OT × 75.000 đồng |
| SIT | Dữ liệu đi qua HR, payroll, GL và ngân hàng có đúng? | OT-07 được truyền và tạo RET-07 |
| Payroll parallel test | Kết quả có khớp với cách tính đối chứng? | Tổng L-07 là 9.700.000 đồng |
| UAT | Người dùng có chấp nhận quy trình, số liệu, quyền và bằng chứng? | HR xác nhận ngày công gốc; kế toán chấp nhận CC-A và khoản truy lĩnh |
| Operational readiness | Đội vận hành có thể xử lý sau go-live? | Runbook replay OT-07 và đối chiếu BK-RET-07 |

UAT phải kiểm tra cả happy path và ngoại lệ. Việc một batch hoàn tất kỹ thuật hoặc một file được ngân hàng tiếp nhận không đủ để kết luận khoản chi đã hoàn tất.

## 3. Phạm vi UAT và nguyên tắc kiểm soát

Bài thực hành dùng dữ liệu giả lập của công ty NS01, giờ Việt Nam, tiền VND. Các mức tiền, lịch công và cách hạch toán chỉ dùng để kiểm thử. Bỏ qua thuế, bảo hiểm và các khoản ngoài dữ kiện; không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật.

Phạm vi gồm:
- Điều chuyển NV-07 từ đơn vị A/CC-A sang B/CC-B giữa tháng 7.
- Kiểm tra lỗi thiếu mapping CC-B và xử lý MAP-07.
- Bảng công TS-A, TS-B và bảng lương L-07.
- Tạm ứng ADV-07 và cấn trừ OFF-07.
- Tệp chi CHI-07 và bằng chứng ngân hàng BK-07.
- OT-07 bị bỏ sót, được HR duyệt hồi tố và tạo RET-07 trong tháng 8.
- Tệp chi CHI-RET-07 và bằng chứng BK-RET-07.
- Đối chiếu chi phí theo kỳ ghi sổ và theo tháng làm việc.
- Quyền U-07, QL-A, QL-B, nhóm payroll, kiểm tra Fiori và báo cáo BI.

Không đưa các giao dịch độc lập khác vào số liệu HR-07. Không cộng bảng lương thường kỳ tháng 8 vì dữ kiện chỉ xét các chứng từ đã nêu.

### 3.1. Các nguyên tắc nghiệm thu

- Giữ nguyên bảng lương L-07 đã khóa.
- Chỉ ghi phần chênh lệch truy lĩnh trong RET-07.
- Phân bổ chi phí theo ngày làm việc gốc.
- Chỉ thanh toán sau khi đúng vai trò lập, duyệt và phát hành.
- Không coi biên nhận tệp là bằng chứng tiền đã chuyển.
- Không ghi nhận lại cùng OT hoặc thông báo ngân hàng.
- Không bỏ chặn hồ sơ khi mapping và đối soát chưa được HR cùng kế toán xác nhận.
- Mọi điều chỉnh có mã tham chiếu, người duyệt và audit trail.

## 4. Dữ liệu nhân viên và quyết định điều chuyển

### 4.1. Hồ sơ nhân sự

| Trường | Giá trị |
|---|---|
| Công ty | NS01 |
| Nhân viên | NV-07 |
| Tài khoản đăng nhập | U-07 |
| Ngày vào làm | 01/07/2026 |
| Quyết định tuyển dụng | TD-07 |
| Quyết định điều chuyển | DC-07 |
| Ngày duyệt DC-07 | 13/07/2026 |
| Ngày giờ hiệu lực | 00:00 ngày 16/07/2026 |
| Đơn vị cũ | A |
| Trung tâm chi phí cũ | CC-A |
| Quản lý cũ | QL-A |
| Đơn vị mới | B |
| Trung tâm chi phí mới | CC-B |
| Quản lý mới | QL-B |

### 4.2. Khoảng hiệu lực phải được kiểm tra

| Khóa hồ sơ | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Hai khoảng phải liên tục, không hở và không chồng lấn. A kết thúc hết ngày 15/07; B bắt đầu đúng 00:00 ngày 16/07. NV-07 vẫn là một nhân viên với cùng employee ID và login ID; điều chuyển không tạo một hồ sơ nhân viên mới.

### 4.3. Kiểm tra lỗi MAP-07

Trong nhánh lỗi, hệ thống đích chưa có CC-B khi nhận DC-07. Kết quả UAT mong đợi:
1. Ghi ngoại lệ MAP-07 với nguyên nhân thiếu CC-B.
2. Chặn chốt lương cho riêng hồ sơ NV-07.
3. Không tự gán toàn bộ tháng về CC-A.
4. Đồng bộ CC-B theo quy trình master data.
5. Gửi bù DC-07 theo cùng mã quyết định gốc.
6. Xác nhận A/CC-A hết 15/07 và B/CC-B bắt đầu 16/07.
7. HR và kế toán đối chiếu rồi ký xác nhận.
8. Chỉ sau sign-off mới bỏ chặn hồ sơ NV-07.

UAT phải lưu cả log lỗi MAP-07 và kết quả thử lại. Chỉ có log gửi bù thành công chưa đủ; cần chứng minh phân công, timesheet và cost allocation sau đồng bộ đều đúng.

## 5. Vai trò người dùng và phân tách nhiệm vụ

| Vai trò | Quyền/trách nhiệm trong UAT | Không được tự thực hiện |
|---|---|---|
| HR Operations | Xác nhận TD-07, DC-07, ngày hiệu lực và OT hồi tố | Tự sửa chứng từ kế toán |
| QL-A | Duyệt công A đến 15/07, xác nhận OT ngày 14/07 | Sửa hồ sơ hiện tại sau điều chuyển |
| QL-B | Duyệt công B từ 16/07 | Duyệt công thuộc A |
| HR Master Data | Xác nhận CC-B và dữ liệu tổ chức | Tự bỏ chặn payroll nếu chưa có xác nhận |
| Integration team | Ghi MAP-07, đồng bộ CC-B và gửi bù DC-07 | Tự xác nhận nghiệp vụ đã đúng |
| PAY-LAP | Lập bảng lương và dữ liệu tính | Duyệt bảng hoặc phát hành tệp chi |
| PAY-DUYET | Kiểm tra và duyệt bảng lương | Tự thay dữ liệu nguồn không có chứng từ |
| Kế toán | Ghi sổ, kiểm tra cost center và khoản phải trả | Duyệt thay vai trò HR |
| Thủ quỹ | Lập tệp chi | Tự phê duyệt chi |
| Người được ủy quyền duyệt chi | Duyệt chi độc lập | Dùng chung tài khoản người lập |
| IAM/SAP Operations | Kiểm tra role, phạm vi và thu hồi quyền | Tự xác nhận nghiệp vụ HR |
| SAP Data Analytics | Kiểm tra headcount và báo cáo | Xem/export lương cá nhân ngoài quyền |

UAT cần dùng named account theo vai trò. Không dùng một tài khoản chung để thực hiện toàn bộ quy trình vì sẽ mất khả năng chứng minh SoD.

## 6. Điều kiện tiên quyết trước khi chạy UAT

Trước khi chạy kịch bản, test lead cần xác nhận:

- Môi trường UAT được phê duyệt và tách khỏi production.
- Master data NS01, A, B, CC-A và CC-B đã được chuẩn bị.
- TD-07 và DC-07 có bản ghi nguồn và trạng thái phê duyệt.
- Lịch làm việc từ thứ Hai đến thứ Sáu, 8 giờ mỗi ngày.
- Quy tắc đơn giá giờ thường, giờ phép và giờ OT được cấu hình.
- Timesheet TS-A và TS-B đã được QL-A/QL-B duyệt.
- ADV-07 và số dư đầu kỳ được thiết lập đúng.
- Quyền PAY-LAP, PAY-DUYET, kế toán, thủ quỹ và người duyệt chi được kiểm tra.
- Tệp chi và bank statement giả lập có thể đối chiếu.
- OT-07 có thể được nhập theo quy trình hồi tố.
- Các mã chứng từ không bị trùng với test run trước.
- Có kế hoạch reset hoặc reversal dữ liệu giữa các lần chạy.

### 6.1. Điều kiện chặn

Nếu CC-B chưa có mapping ở hệ thống đích, MAP-07 phải được mở và hồ sơ NV-07 phải bị chặn khỏi chốt lương. Người kiểm thử không được bỏ qua lỗi bằng cách nhập trực tiếp CC-A hoặc thay đổi ngày hiệu lực. Đây là điều kiện kiểm thử bắt buộc, không phải lỗi có thể bỏ qua để đạt tỷ lệ pass.

## 7. Kịch bản UAT tổng thể

~~~mermaid
flowchart TD
    A[HR xác nhận TD-07 và DC-07] --> B[Kiểm tra CC-B và khoảng hiệu lực]
    B --> C{Mapping sẵn sàng?}
    C -->|Không| D[MAP-07: chặn NV-07]
    D --> E[Đồng bộ CC-B và gửi bù DC-07]
    E --> F[HR và kế toán ký xác nhận]
    C -->|Có| F
    F --> G[Đối chiếu TS-A và TS-B]
    G --> H[PAY-LAP lập L-07]
    H --> I[PAY-DUYET duyệt, kế toán post]
    I --> J[CHI-07 và đối chiếu BK-07]
    J --> K[HR xác nhận OT-07 bị bỏ sót]
    K --> L[HR duyệt hồi tố, lập RET-07]
    L --> M[Đối chiếu CC-A và JL-RET-07]
    M --> N[CHI-RET-07 và BK-RET-07]
    N --> O[Đối soát hai kỳ, quyền và báo cáo]
    O --> P[HR cùng kế toán ký UAT]
~~~

Sơ đồ thể hiện trình tự nghiệm thu. Các bước có thể được thực hiện trên test cycle có kiểm soát, nhưng không được bỏ qua dependency hoặc sign-off trước khi chạy bước tiếp theo.

## 8. Kiểm tra bảng công và công thức tính

### 8.1. Quy tắc dữ liệu

- Lịch giả lập: thứ Hai đến thứ Sáu, 8 giờ/ngày.
- Giờ thường và phép có lương: 50.000 đồng/giờ.
- Giờ làm thêm đã duyệt: 75.000 đồng/giờ, nằm ngoài giờ thường.
- Ngày 09/07: 8 giờ phép có lương.
- Số dư phép đầu tháng: 16 giờ.
- Số dư phép cuối tháng: 8 giờ.
- Phụ cấp một lần: 200.000 đồng cho B.
- Không có phụ cấp khác.

### 8.2. Bảng công đã duyệt lúc 18:00 ngày 31/07

| Bảng công | Trung tâm chi phí | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |
| Tổng | | 176 | 8 | 4 | 200.000 | 9.700.000 |

184 giờ theo lịch gồm 176 giờ thực làm trong ca và 8 giờ phép có lương. Bốn giờ OT của B diễn ra ngày 21/07, thuộc khoảng B/CC-B và nằm ngoài 184 giờ theo lịch.

### 8.3. Tự tính để xác nhận expected result

- TS-A: (80 + 8) × 50.000 = 4.400.000 đồng.
- TS-B: 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000 đồng.
- Tổng L-07: 4.400.000 + 5.300.000 = 9.700.000 đồng.

Ngày phép 09/07 thuộc khoảng A/CC-A. Bốn giờ OT ngày 21/07 thuộc khoảng B/CC-B. UAT phải xác nhận cả phép tính lẫn cost center; chỉ đúng tổng tiền nhưng sai phân bổ vẫn là fail.

## 9. Nghiệm thu bảng lương gốc L-07

PAY-LAP lập L-07 từ TS-A và TS-B. PAY-DUYET kiểm tra tổng, dữ liệu công và phân bổ trước khi duyệt. Kế toán ghi sổ theo chứng từ được duyệt.

| Chứng từ | Ngày | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| JL-07-A | 31/07 | Chi phí CC-A | Lương phải trả | 4.400.000 |
| JL-07-B | 31/07 | Chi phí CC-B | Lương phải trả | 5.300.000 |

Expected result:
- L-07 ghi tổng chi phí 9.700.000 đồng.
- CC-A chịu 4.400.000 đồng.
- CC-B chịu 5.300.000 đồng.
- Hai bảng công đã được quản lý tương ứng duyệt.
- L-07 có trạng thái duyệt/khóa theo quy trình.
- Không có dòng OT-07 bị bỏ sót trong bản gốc.
- Sau khi khóa, không sửa trực tiếp L-07.

UAT phải lưu payroll register, timesheet approval, cost allocation, posting document và trạng thái khóa. Người kiểm thử cần đối chiếu chi tiết NV-07 với tổng bảng, không chỉ nhìn tổng công ty.

## 10. Nghiệm thu tạm ứng, cấn trừ và khoản phải trả

Ngày 10/07, NV-07 nhận tạm ứng ADV-07 là 1.000.000 đồng. Số dư tạm ứng và lương phải trả đầu kỳ bằng 0.

| Chứng từ | Ngày | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| ADV-07 | 10/07 | Tạm ứng | Tiền gửi | 1.000.000 |
| OFF-07 | 31/07 | Lương phải trả | Tạm ứng | 1.000.000 |

Đối chiếu:
- Chi phí L-07: 9.700.000 đồng.
- Tạm ứng đã chi: 1.000.000 đồng.
- OFF-07 cấn trừ: 1.000.000 đồng.
- Lương còn phải trả: 8.700.000 đồng.

Không cộng ADV-07 vào chi phí lương lần thứ hai. Đây là khoản tiền ứng trước, sau đó được cấn trừ vào khoản phải trả.

## 11. Nghiệm thu tệp chi CHI-07 và BK-07

Sau khi bảng lương được duyệt và kế toán ghi sổ:
1. Thủ quỹ lập tệp CHI-07.
2. Tệp có đúng một dòng cho NV-07.
3. Người được ủy quyền duyệt chi độc lập.
4. Lưu file reference, checksum hoặc dấu kiểm tra nếu hệ thống hỗ trợ.
5. Nhận biên nhận kỹ thuật từ kênh ngân hàng.
6. Đối chiếu giao dịch với BK-07 ngày 03/08.
7. Chỉ sau bằng chứng BK-07 mới xác nhận khoản 8.700.000 đã được chi.

Biên nhận tệp không đủ để tất toán. UAT phải phân biệt trạng thái file sent/received với giao dịch ngân hàng đã ghi nợ.

| Đối tượng | Expected result |
|---|---|
| CHI-07 | Một dòng NV-07 |
| Amount | 8.700.000 đồng |
| Approval | Người duyệt chi độc lập với người lập |
| Bank evidence | BK-07 ngày 03/08 |
| AP/payroll payable | Được giảm đúng 8.700.000 |
| Duplicate handling | Gửi lại cùng thông báo không tạo khoản chi thứ hai |

## 12. Nghiệm thu khoản OT truy lĩnh OT-07

### 12.1. Dữ kiện truy lĩnh

Ngày 05/08, QL-A xác nhận phiếu OT-07 bị bỏ sót gồm 2 giờ làm thêm vào ngày 14/07. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố.

Ngày làm việc gốc 14/07 thuộc khoảng NV-07/A và trung tâm CC-A. Dù phát hiện và duyệt bổ sung trong tháng 8, chi phí vẫn phải được phân bổ về CC-A theo ngày làm việc gốc. Người duyệt bác phương án chuyển khoản này sang CC-B.

### 12.2. Tính khoản chênh lệch

2 giờ × 75.000 đồng/giờ = 150.000 đồng.

RET-07 chỉ ghi phần chênh 150.000 đồng trong tháng 8 về CC-A. Không chạy lại toàn bộ L-07, không tạo một bảng lương tháng 7 mới và không sửa bản L-07 đã khóa.

### 12.3. Luồng nghiệm thu

1. QL-A xác nhận OT-07 ngày 14/07 vào 05/08.
2. HR kiểm tra ngày làm việc và lịch sử phân công.
3. HR phê duyệt hồi tố ngày 06/08.
4. Payroll đọc phiếu OT đã duyệt.
5. Hệ thống xác định 14/07 thuộc A/CC-A.
6. RET-07 tạo đúng phần chênh 150.000 đồng.
7. Kế toán ghi JL-RET-07 vào chi phí CC-A.
8. PAY-DUYET hoặc vai trò có thẩm quyền kiểm tra theo quy trình.
9. Lưu bằng chứng và giữ nguyên L-07.

### 12.4. Expected result

- OT-07 có 2 giờ, ngày làm việc 14/07.
- Có xác nhận của QL-A và phê duyệt hồi tố của HR.
- RET-07 bằng 150.000 đồng.
- Chi phí thuộc CC-A.
- Không có khoản 150.000 nào chuyển sang CC-B.
- L-07 vẫn giữ nguyên 9.700.000 đồng.
- Không phát sinh một khoản OT hoặc payroll adjustment thứ hai khi replay OT-07.

## 13. Nghiệm thu tệp chi bổ sung CHI-RET-07

Tệp CHI-RET-07 có đúng một dòng 150.000 đồng. Tệp được lập sau khi RET-07 và bút toán JL-RET-07 đã được duyệt theo quy trình. Người duyệt chi phải độc lập với người lập.

Ngày 07/08, BK-RET-07 xác nhận khoản chi 150.000 đồng.

| Kiểm tra | Expected result |
|---|---|
| Payroll adjustment | RET-07 đúng 150.000 |
| Cost center | CC-A |
| Journal | JL-RET-07: Nợ chi phí CC-A / Có lương phải trả |
| Payment file | CHI-RET-07 đúng một dòng 150.000 |
| Bank evidence | BK-RET-07 ngày 07/08 |
| Duplicate OT replay | Không tạo RET-07 thứ hai |
| Duplicate bank notice | Không tạo payment posting thứ hai |
| Final payable | 0 sau khi đối chiếu BK-RET-07 |

Nếu ngân hàng hoặc middleware gửi lại cùng thông báo BK-RET-07, hệ thống phải nhận diện theo transaction reference/event ID hoặc khóa duy nhất được thiết kế. Thông báo lặp có thể được ghi nhận trong log, nhưng không tạo thêm dòng chi, bút toán hoặc khoản phải trả.

## 14. Đối chiếu tổng thể hai kỳ

### 14.1. Chứng từ được cung cấp

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 10/07 | ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| 31/07 | OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |
| 03/08 | BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |
| 06/08 | JL-RET-07 | Chi phí CC-A | Lương phải trả | 150.000 |
| 07/08 | BK-RET-07 | Lương phải trả | Tiền gửi | 150.000 |

### 14.2. Tổng theo kỳ ghi sổ

| Kỳ ghi sổ | Chi phí |
|---|---:|
| Tháng 7 | 9.700.000 |
| Tháng 8 | 150.000 |
| Tổng | 9.850.000 |

RET-07 được ghi trong tháng 8, vì vậy báo cáo theo posting period thể hiện thêm 150.000 đồng ở tháng 8. L-07 tháng 7 không bị sửa.

### 14.3. Tổng theo tháng làm việc sau hồi tố

| Trung tâm chi phí | Chi phí |
|---|---:|
| CC-A | 4.550.000 |
| CC-B | 5.300.000 |
| Tổng | 9.850.000 |

CC-A gồm 4.400.000 đồng từ L-07 và 150.000 đồng OT ngày 14/07 được truy lĩnh. CC-B giữ 5.300.000 đồng. Không chuyển khoản truy lĩnh sang B chỉ vì RET-07 được xử lý trong tháng 8.

### 14.4. Phân biệt chi phí, tệp lương và dòng tiền

| Chỉ tiêu | Số tiền | Cách hiểu |
|---|---:|---|
| Chi phí L-07 | 9.700.000 | Chi phí ghi nhận tháng 7 |
| RET-07 | 150.000 | Chi phí bổ sung ghi nhận tháng 8, thuộc CC-A theo ngày làm việc |
| Tổng chi phí hai kỳ | 9.850.000 | Không tính bảng lương thường kỳ tháng 8 |
| CHI-07 | 8.700.000 | Tệp chi lương còn phải trả sau cấn trừ |
| CHI-RET-07 | 150.000 | Tệp chi truy lĩnh |
| Tổng hai tệp lương | 8.850.000 | 8.700.000 + 150.000 |
| ADV-07 | 1.000.000 | Tiền ứng đã chi trước |
| Tổng tiền ra gồm tạm ứng | 9.850.000 | Hai tệp lương cộng tiền ứng |

Không cộng ADV-07 vào chi phí lương lần nữa. Không nhầm tổng hai tệp chi 8.850.000 với tổng tiền ra gồm tạm ứng 9.850.000.

### 14.5. Số dư sau ngày 07/08

Sau khi BK-07 và BK-RET-07 được đối chiếu:
- Lương phải trả bằng 0.
- Tạm ứng bằng 0.
- Không còn khoản thanh toán đang chờ trong phạm vi chứng từ bài tập.
- Không có payment posting trùng.
- Không có bảng lương thường kỳ tháng 8 trong phạm vi đối chiếu.

## 15. Nghiệm thu quyền và phê duyệt

UAT phải kiểm tra quyền theo ngày hiệu lực và vai trò. Việc HR nhìn thấy hồ sơ không có nghĩa người dùng được phép duyệt công, post hoặc xem lương.

| Mốc | Quyền được giữ | Kết quả phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công hoặc xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp L-07 hoặc tự duyệt tệp chi |
| 01/09 | Người có quyền lưu trữ tra lịch sử theo phạm vi | U-07 đăng nhập hoặc giao dịch sau khi nghỉ việc |

Kiểm tra quyền kế thừa từ nhóm cũ. Trong bản sao test, cố ý giữ nhầm role A để tái hiện lỗi, sau đó thu hồi đúng nguồn cấp và thử bằng phiên mới. Lưu mã yêu cầu, người thực hiện, thời điểm và kết quả trước/sau.

### 15.1. Kiểm tra Fiori INC-07

Trong nhánh Fiori, U-07 vẫn thấy ứng dụng nhưng thao tác cho B bị từ chối lúc 08:10 ngày 16/07 vì role mới thiếu scope B. INC-07 ghi nhận lỗi.

Sau khi được duyệt và bổ sung đúng phạm vi:
- Thử lại lúc 09:00 ngày 16/07 bằng phiên mới.
- Yêu cầu cho B thành công.
- Yêu cầu cho A vẫn bị từ chối.
- Lưu cả kết quả 08:10 và 09:00.

Không kết luận lỗi đã xử lý chỉ vì role assignment thay đổi hoặc ứng dụng hiển thị. Phải kiểm tra hành vi thật theo cả hai phạm vi.

### 15.2. Nghỉ việc TV-07

TV-07 có hiệu lực từ 00:00 ngày 01/09. Thử trên bản sao, không tính thêm lương. Sau thời điểm này, U-07 không được đăng nhập hoặc thực hiện giao dịch. Chỉ người có quyền lưu trữ mới được tra lịch sử theo phạm vi. Giữ audit trail và chứng từ lương theo chính sách lưu trữ.

## 16. Nghiệm thu báo cáo headcount và bảo mật BI

Bổ sung 9 nhân viên nền ở A và 7 ở B không thay đổi trong kỳ. Họ chỉ tham gia phép đếm, không nằm trong bảng lương thử.

| Mốc | Đơn vị A | Đơn vị B | Tổng nhân viên khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 có hiệu lực | 9 | 7 | 16 |

Điều chuyển làm headcount A giảm một và B tăng một, tổng vẫn là 17. Khi TV-07 có hiệu lực, NV-07 không còn là nhân viên active và tổng giảm còn 16.

| Tài khoản BI | Được xem | Bị từ chối |
|---|---|---|
| BI-A | Số người tổng hợp của A | Lương cá nhân, chi tiết nhân viên, export |
| BI-AB | Số người tổng hợp của A và B | Lương cá nhân, chi tiết nhân viên, export |
| BI-0 | Không thấy dữ liệu | Mọi số liệu và chi tiết thuộc phạm vi |

UAT cần kiểm tra dashboard, drill-down, export và API/query nếu nằm trong phạm vi. Cả ba tài khoản đều không được xem lương cá nhân qua chi tiết hoặc tải tệp.

## 17. Kịch bản UAT chi tiết theo người thực hiện

| Bước | Người thực hiện | Hành động | Kết quả chấp nhận |
|---|---|---|---|
| UAT-01 | HR | Kiểm tra TD-07, DC-07 và ngày hiệu lực | Hồ sơ NV-07 duy nhất, hai khoảng ngày đúng |
| UAT-02 | Integration/HR master | Tái hiện thiếu CC-B | MAP-07 mở, riêng NV-07 bị chặn |
| UAT-03 | Master data owner | Đồng bộ CC-B và gửi bù DC-07 | CC-B đúng NS01, quyết định áp dụng một lần |
| UAT-04 | HR + kế toán | Đối chiếu khoảng A/B và ký | Không gap/overlap, bỏ chặn được phê duyệt |
| UAT-05 | QL-A/QL-B | Xem và duyệt TS-A/TS-B | Đúng người duyệt theo ngày làm việc |
| UAT-06 | PAY-LAP | Tính L-07 | 9.700.000, đúng cost center |
| UAT-07 | PAY-DUYET | Review và duyệt L-07 | Người lập không tự duyệt |
| UAT-08 | Kế toán | Post JL-07-A/B và OFF-07 | Chi phí 9.7m, cấn trừ 1m |
| UAT-09 | Thủ quỹ/approver | Lập và duyệt CHI-07 | Một dòng NV-07, 8.7m |
| UAT-10 | Kế toán/Treasury | Đối chiếu BK-07 | Khoản chi 8.7m được xác nhận |
| UAT-11 | QL-A/HR | Xác nhận OT-07 và duyệt hồi tố | 2 giờ ngày 14/07 được duyệt |
| UAT-12 | Payroll | Chạy RET-07 | 150.000 về CC-A, L-07 giữ nguyên |
| UAT-13 | Kế toán | Post JL-RET-07 | Chi phí bổ sung 150.000 |
| UAT-14 | Thủ quỹ/approver | Lập và duyệt CHI-RET-07 | Đúng một dòng 150.000 |
| UAT-15 | Kế toán/Treasury | Đối chiếu BK-RET-07 | Khoản chi được xác nhận, không trùng |
| UAT-16 | HR/Finance | Đối chiếu hai cách nhìn báo cáo | Posting 9.7m + 0.15m; work CC-A 4.55m, CC-B 5.3m |
| UAT-17 | IAM/SAP Ops | Kiểm tra U-07, QL-A/B, Fiori, TV-07 | Quyền đúng scope và thời điểm |
| UAT-18 | Data Analytics | Kiểm tra headcount và BI | 17 rồi 16; không lộ lương cá nhân |
| UAT-19 | HR + kế toán | Review evidence và ký UAT | Không còn critical defect, số dư khớp |

Mỗi bước phải ghi test run ID, môi trường, dữ liệu đầu vào, người chạy, thời điểm, expected result, actual result, evidence reference và trạng thái pass/fail/blocked.

## 18. Kiểm thử âm tính và chống xử lý lặp

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-NEG-01 | CC-B chưa có khi nhận DC-07 | MAP-07 mở, NV-07 không được chốt lương |
| UAT-NEG-02 | Gán toàn bộ tháng về CC-A | Bị từ chối, không che giấu lỗi mapping |
| UAT-NEG-03 | Khoảng A/B chồng lấn hoặc bị hở | UAT fail |
| UAT-NEG-04 | Người lập PAY-LAP tự duyệt | Bị chặn |
| UAT-NEG-05 | Người lập tự duyệt hoặc phát hành tệp chi | Bị chặn theo SoD |
| UAT-NEG-06 | Sửa trực tiếp L-07 sau khi khóa | Bị từ chối; dùng quy trình hồi tố |
| UAT-NEG-07 | Phân bổ OT ngày 14/07 sang CC-B | Đối soát phát hiện sai |
| UAT-NEG-08 | Replay OT-07 | Không tạo RET-07 hoặc chi phí lần hai |
| UAT-NEG-09 | Replay thông báo BK-RET-07 | Không tạo payment posting thứ hai |
| UAT-NEG-10 | QL-A sửa hồ sơ hiện tại sau 16/07 | Bị từ chối |
| UAT-NEG-11 | U-07 ghi công cho A sau 16/07 | Bị từ chối |
| UAT-NEG-12 | U-07 xem lương cá nhân người khác | Bị từ chối và audit |
| UAT-NEG-13 | BI-A export chi tiết lương | Bị từ chối |
| UAT-NEG-14 | U-07 đăng nhập sau TV-07 | Bị từ chối |
| UAT-NEG-15 | Tổng tiền đúng nhưng cost center sai | UAT fail |
| UAT-NEG-16 | Có biên nhận CHI-07 nhưng chưa có BK-07 | Không được tất toán |

Các negative test phải được chạy trên môi trường và dữ liệu an toàn. Không phát hành khoản chi thật hoặc thay đổi hồ sơ production để chứng minh một thao tác bị từ chối.

## 19. Bằng chứng UAT cần nộp

| Nhóm | Bằng chứng |
|---|---|
| HR | TD-07, DC-07, ngày hiệu lực, phê duyệt OT-07 và sign-off |
| Master data | Bằng chứng CC-B được đồng bộ và đúng NS01 |
| Integration | MAP-07, log gửi bù DC-07, kết quả đối chiếu trước/sau |
| Timesheet | TS-A, TS-B, QL-A/QL-B approvals và OT-07 |
| Payroll | L-07, RET-07, payroll register, cost allocation và trạng thái khóa |
| Finance | JL-07-A/B, ADV-07, OFF-07, JL-RET-07, số dư AP/advance |
| Treasury | CHI-07, BK-07, CHI-RET-07, BK-RET-07 và kết quả dedup |
| IAM/SAP Operations | Role trước/sau, inherited access, Fiori INC-07, TV-07 negative test |
| Data Analytics | Headcount theo ngày, chi phí theo kỳ, BI-A/BI-AB/BI-0 access test |
| Test lead | Test script, run ID, defect log, retest và UAT summary |

Bằng chứng phải thể hiện mã chứng từ, thời điểm, môi trường và người thực hiện. Không đưa mật khẩu, token, tài khoản ngân hàng thật hoặc dữ liệu lương thật vào hồ sơ UAT.

## 20. Quản lý defect và retest

Defect UAT phải gắn với yêu cầu nghiệp vụ, test ID và bằng chứng. Ví dụ:
- MAP-07: thiếu CC-B làm hồ sơ NV-07 không thể phân bổ đúng.
- Sai cost center: OT ngày 14/07 bị đưa sang CC-B.
- Double count: phát lại OT-07 tạo RET-07 thứ hai.
- Payment mismatch: CHI-RET-07 có nhiều hơn một dòng hoặc BK-RET-07 bị ghi nhận hai lần.
- Fiori INC-07: thao tác B bị từ chối do thiếu scope.
- BI security: tài khoản xem số tổng hợp có thể drill-down ra lương cá nhân.

Quy trình retest:
1. Giữ expected/actual result trước sửa.
2. Xác định nguyên nhân gốc và thay đổi được phê duyệt.
3. Reset dữ liệu hoặc reverse theo kế hoạch, không xóa audit.
4. Chạy lại đúng test case bằng phiên bản dữ liệu đã ghi nhận.
5. Kiểm tra cả tác động phụ và kết quả trước/sau.
6. Lưu bằng chứng retest.
7. Người dùng nghiệp vụ xác nhận defect đã được xử lý.

Không đóng MAP-07 chỉ vì gửi bù thành công; phải xác nhận phân công, bảng công và phân bổ chi phí. Không đóng defect payment chỉ vì file được gửi; phải đối chiếu BK-07 hoặc BK-RET-07.

## 21. Tiêu chí ký nghiệm thu của HR và kế toán

### 21.1. HR xác nhận

HR chịu trách nhiệm xác nhận:
- TD-07 và DC-07 hợp lệ.
- Ngày hiệu lực 16/07 đúng.
- Khoảng A/B không hở hoặc chồng lấn.
- QL-A/QL-B duyệt công đúng thời gian.
- OT-07 ngày 14/07 được xác nhận và duyệt hồi tố đúng quy trình.
- RET-07 phản ánh phần chênh 150.000 đồng.
- Quyền HR và quyền quản lý không bị mở rộng ngoài phạm vi.
- Hồ sơ và lịch sử được lưu đúng chính sách.

### 21.2. Kế toán xác nhận

Kế toán chịu trách nhiệm xác nhận:
- CC-A/CC-B đúng theo ngày làm việc.
- L-07 ghi 9.700.000 đồng và không bị sửa sau khóa.
- ADV-07/OFF-07 cấn trừ đúng 1.000.000 đồng.
- Khoản còn phải trả ban đầu là 8.700.000 đồng.
- JL-RET-07 ghi 150.000 đồng về CC-A.
- CHI-07/BK-07 và CHI-RET-07/BK-RET-07 được đối chiếu.
- Sau 07/08, lương phải trả và tạm ứng đều bằng 0.
- Báo cáo theo kỳ ghi sổ và tháng làm việc được giải thích.
- Không có khoản chi hoặc chi phí trùng.

### 21.3. Xác nhận liên phòng ban

HR và kế toán cùng ký khi:
- MAP-07 đã được xử lý.
- Hai khoảng hiệu lực và cost center đã khớp.
- Bảng công, L-07 và RET-07 có bằng chứng duyệt.
- Tệp chi có bank evidence.
- Các số dư và báo cáo khớp.
- Các ngoại lệ còn lại có owner, biện pháp và thời hạn được duyệt.

## 22. Điều kiện Go/No-go

**Go** khi toàn bộ kiểm thử critical đạt, số liệu được đối chiếu, quyền đúng, bằng chứng đầy đủ và HR cùng kế toán ký nghiệm thu.

**No-go hoặc defer** nếu:
- CC-B chưa được đồng bộ hoặc MAP-07 chưa được xử lý.
- Khoảng hiệu lực sai, có gap/overlap.
- NV-07 bị chốt lương theo CC-A cho cả tháng.
- L-07 bị sửa trực tiếp sau khi khóa.
- OT-07 bị phân bổ sai sang CC-B.
- RET-07 không bằng 150.000 đồng hoặc phát sinh lần hai.
- CHI-07/BK-07 hoặc CHI-RET-07/BK-RET-07 không khớp.
- Số dư lương phải trả hoặc tạm ứng còn khác 0 sau 07/08 mà không có giải thích.
- Người lập tự duyệt hoặc tự phát hành chi.
- U-07/QL-A còn quyền ngoài scope.
- Fiori chưa chứng minh được B cho phép và A từ chối.
- BI làm lộ lương cá nhân hoặc cho export ngoài quyền.
- Thiếu sign-off HR hoặc kế toán.

## 23. Tình huống thực hành HR-07: tự nghiệm thu

### Đề bài

NS01 có NV-07/U-07 vào làm ngày 01/07/2026 theo TD-07. NV-07 thuộc A/CC-A từ 01/07 đến hết 15/07, QL-A duyệt công; từ 00:00 ngày 16/07 chuyển sang B/CC-B theo DC-07 được duyệt ngày 13/07, QL-B duyệt công. Hệ thống đích ban đầu chưa có CC-B, tạo MAP-07. Chặn chốt lương riêng NV-07, đồng bộ CC-B, gửi bù DC-07, kiểm tra khoảng hiệu lực và chỉ bỏ chặn sau khi HR/kế toán ký.

Bảng công đã duyệt lúc 18:00 ngày 31/07:
- TS-A: 80 giờ thường, 8 giờ phép có lương, chi phí 4.400.000 đồng.
- TS-B: 96 giờ thường, 4 giờ OT ngày 21/07, phụ cấp 200.000 đồng, chi phí 5.300.000 đồng.
- Giờ thường/phép 50.000 đồng/giờ; OT 75.000 đồng/giờ.
- Tổng 184 giờ theo lịch gồm 176 giờ thực làm và 8 giờ phép; 4 giờ OT nằm ngoài giờ theo lịch.

ADV-07 là 1.000.000 đồng ngày 10/07. L-07 ghi chi phí 9.700.000 đồng. OFF-07 cấn trừ 1.000.000 đồng; còn phải trả 8.700.000 đồng. CHI-07 có một dòng NV-07 và BK-07 xác nhận thanh toán ngày 03/08.

Ngày 05/08, QL-A xác nhận OT-07 bị bỏ sót: 2 giờ ngày 14/07. HR duyệt hồi tố ngày 06/08. RET-07 chỉ ghi 150.000 đồng về CC-A; L-07 giữ nguyên. CHI-RET-07 có đúng một dòng 150.000 đồng; BK-RET-07 xác nhận ngày 07/08. Phát lại OT-07 hoặc thông báo BK-RET-07 không tạo giao dịch lần hai. Sau 07/08, lương phải trả và tạm ứng bằng 0.

Theo kỳ ghi sổ: tháng 7 là 9.700.000 đồng, tháng 8 thêm 150.000 đồng. Theo tháng làm việc: CC-A 4.550.000 đồng, CC-B 5.300.000 đồng. Hai tệp lương tổng 8.850.000 đồng; cộng tiền ứng ADV-07, tổng tiền ra là 9.850.000 đồng. Không tính bảng lương thường kỳ tháng 8.

### Câu hỏi nghiệm thu

1. MAP-07 phải chặn phần nào và cần những điều kiện gì trước khi bỏ chặn?
2. Bằng chứng nào chứng minh DC-07 được áp dụng đúng một lần và hai khoảng hiệu lực liên tục?
3. Tự tính TS-A, TS-B và tổng L-07.
4. Sau ADV-07 và OFF-07, khoản phải trả là bao nhiêu?
5. Vì sao OT ngày 14/07 được phân bổ về CC-A dù RET-07 ghi trong tháng 8?
6. Tại sao không chạy lại hoặc sửa L-07?
7. Cần bằng chứng nào để xác nhận CHI-07 và CHI-RET-07 đã được thanh toán?
8. Phân biệt tổng hai tệp lương với tổng tiền ra gồm khoản ứng trước.
9. Sau 07/08, các số dư nào phải bằng 0?
10. Kết quả Fiori lúc 08:10 và 09:00 cần chứng minh điều gì?
11. Headcount thay đổi ra sao tại 15/07, 16/07, 31/07 và sau TV-07?
12. Những điều kiện nào khiến HR hoặc kế toán từ chối ký nghiệm thu?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Chặn chốt lương riêng hồ sơ NV-07 do thiếu CC-B; không gán toàn tháng về CC-A. Đồng bộ CC-B, gửi bù DC-07, đối chiếu hai khoảng ngày và cần HR cùng kế toán ký.
2. Bản ghi nhân viên duy nhất; DC-07 một lần; A kết thúc hết 15/07; B bắt đầu 16/07; CC-B thuộc NS01; log mapping và lần gửi bù; báo cáo effective dating.
3. TS-A = (80+8)×50.000 = 4.400.000. TS-B = 96×50.000 + 4×75.000 + 200.000 = 5.300.000. Tổng L-07 = 9.700.000.
4. 9.700.000 − 1.000.000 = 8.700.000 đồng.
5. Ngày làm việc gốc 14/07 thuộc A/CC-A. Ngày duyệt hồi tố và ngày ghi sổ không thay đổi đơn vị chịu chi phí của ngày làm việc.
6. L-07 đã được duyệt và khóa. Truy lĩnh chỉ tạo phần chênh lệch RET-07 150.000 đồng trong tháng 8, giữ audit trail của bảng gốc.
7. CHI-07 và CHI-RET-07 có đúng số dòng/số tiền; BK-07 ngày 03/08 và BK-RET-07 ngày 07/08 là bằng chứng ngân hàng; đối chiếu payment reference và không xử lý thông báo lặp.
8. Hai tệp lương: 8.700.000 + 150.000 = 8.850.000. Cộng ADV-07 đã chi 1.000.000 thì tổng tiền ra 9.850.000. ADV là ứng trước, không cộng lại vào chi phí lương.
9. Lương phải trả và tạm ứng đều bằng 0.
10. Lúc 08:10 B bị từ chối do thiếu scope; sau phê duyệt sửa, 09:00 bằng phiên mới B được phép, A vẫn bị từ chối.
11. 15/07: A10/B7/tổng17. 16/07 và 31/07: A9/B8/tổng17. Sau TV-07: tổng16.
12. Từ chối ký nếu mapping, ngày hiệu lực, cost center, bảng công, truy lĩnh, payment evidence, số dư, quyền hoặc báo cáo chưa đạt; đặc biệt nếu có duplicate hoặc thiếu bằng chứng.

</details>

## 24. Checklist nghiệm thu cuối cùng

1. **Phạm vi và dữ liệu:** NS01, NV-07, TD-07, DC-07 và các mã chứng từ được nhận diện.
2. **Ngày hiệu lực:** A/CC-A hết 15/07; B/CC-B bắt đầu 16/07.
3. **MAP-07:** thiếu CC-B được ghi nhận, chặn đúng hồ sơ, gửi bù và có sign-off.
4. **Bảng công:** TS-A, TS-B và người duyệt đúng theo khoảng hiệu lực.
5. **Công thức lương:** 4.400.000 + 5.300.000 = 9.700.000.
6. **Tạm ứng:** ADV-07 và OFF-07 cấn trừ đúng 1.000.000.
7. **Khoản phải trả:** L-07 còn 8.700.000 sau cấn trừ.
8. **Bảng gốc:** L-07 được giữ nguyên sau khóa.
9. **Tệp chi đầu:** CHI-07 một dòng 8.700.000, có BK-07.
10. **OT hồi tố:** OT-07 hai giờ ngày 14/07 được HR duyệt.
11. **RET-07:** đúng 150.000 đồng, phân bổ CC-A.
12. **Tệp chi bổ sung:** CHI-RET-07 một dòng 150.000, có BK-RET-07.
13. **Idempotency:** replay OT và bank notification không tạo bản ghi hoặc thanh toán trùng.
14. **Số dư cuối:** lương phải trả và tạm ứng bằng 0 sau 07/08.
15. **Báo cáo:** posting period 9.7m tháng 7 + 0.15m tháng 8; work period CC-A 4.55m, CC-B 5.3m.
16. **Phân quyền:** U-07, QL-A, QL-B, PAY-LAP, PAY-DUYET và approver đúng SoD.
17. **Fiori:** kết quả từ chối 08:10 và cho phép B/ từ chối A lúc 09:00 có bằng chứng.
18. **Nghỉ việc:** TV-07 có hiệu lực 01/09, U-07 không thể đăng nhập hoặc giao dịch.
19. **Headcount:** 17 người sau điều chuyển, 16 sau nghỉ việc.
20. **BI:** BI-A/BI-AB/BI-0 đúng phạm vi, không lộ lương cá nhân hoặc export.
21. **Bằng chứng:** đủ HR, integration, payroll, finance, treasury, IAM/operations và analytics.
22. **Sign-off:** HR và kế toán cùng xác nhận, các owner liên quan ký theo RACI.

UAT khoản truy lĩnh đạt khi người dùng chứng minh được khoản OT bị bỏ sót được xác nhận đúng ngày làm việc, phê duyệt hồi tố hợp lệ, ghi nhận phần chênh lệch đúng cost center và kỳ, thanh toán đúng một lần, không sửa bảng lương gốc đã khóa, số dư được đối chiếu và báo cáo giải thích được cả kỳ ghi sổ lẫn tháng làm việc. Chỉ khi HR và kế toán cùng chấp nhận bằng chứng đầu-cuối, doanh nghiệp mới có cơ sở ký nghiệm thu quy trình.

