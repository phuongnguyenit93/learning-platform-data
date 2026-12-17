# Nghiệm thu đóng dự án khi còn giờ công bị trả lại, cam kết mở hoặc chi phí chưa quyết toán

## Mục tiêu và phạm vi

Một dự án đã bàn giao không nhất thiết đã sẵn sàng đóng trên SAP. Giờ công bị trả lại có thể làm thiếu chi phí; đơn mua hàng còn mở tiếp tục giữ ngân sách; quy tắc quyết toán sai có thể để chi phí nằm lại trên WBS. Đổi trạng thái không thay thế việc xử lý các vấn đề đó.

Bài học thuộc SAP_FUNCTIONAL, tập trung đối chiếu PS với ghi nhận thời gian, MM, CO và FI khi kết thúc dự án dịch vụ. Sau bài học, bạn có thể:

- Phân biệt nghiệm thu của khách, hoàn thành kỹ thuật, quyết toán chi phí và thu hồi công nợ.
- Lập danh sách việc còn mở theo WBS và chứng từ gốc, thay vì chỉ xem tổng tiền.
- Xử lý giờ bị trả lại mà không khai tăng giờ hoặc ghi trùng chi phí.
- Phân biệt nghiệm thu phần đã thực hiện với giải phóng cam kết phần không còn thực hiện.
- Kiểm tra đối tượng nhận quyết toán, số dư sau quyết toán và bằng chứng cho quyết định đóng.

Đây là hướng dẫn kiểm thử trong bản sao học tập, không phải yêu cầu thao tác trên SAP đang vận hành. Tên ứng dụng, giao dịch và hạn chế trạng thái phụ thuộc phiên bản, loại dự án và cấu hình. Bài dùng thuật ngữ WBS, TECO và CLSD của PS; không đồng nhất chúng với mọi giai đoạn của Customer Projects trong SAP S/4HANA Cloud Public Edition.

## 1. Bốn kết luận phải được kiểm tra riêng

| Kết luận | Câu hỏi cần trả lời | Bằng chứng chính |
|---|---|---|
| Đã nghiệm thu | Khách chấp nhận phạm vi, khối lượng nào, vào ngày nào? | Biên bản nghiệm thu có tham chiếu hợp đồng và WBS |
| Đã hoàn thành kỹ thuật | Còn công việc thực hiện, giờ cần xác nhận hoặc đầu việc logistics nào không? | Xác nhận công việc, danh sách ngoại lệ, trạng thái từng đối tượng |
| Đã hoàn tất xử lý tài chính dự án | Đủ chi phí, cam kết đã xử lý, quyết toán đúng người nhận chưa? | Dòng chi phí và cam kết, quy tắc và nhật ký quyết toán |
| Đã thu hết tiền | Khoản phải thu nào còn mở, ai tiếp tục thu hồi? | Sổ chi tiết khách hàng và đối trừ thanh toán |

Trong PS cổ điển, TECO thể hiện hoàn thành kỹ thuật, còn CLSD là trạng thái đóng. Không dùng hai nhãn này như bằng chứng tự thân rằng mọi nghiệp vụ đã hết. Phải xem trạng thái hệ thống, trạng thái người dùng và các nghiệp vụ được phép hoặc bị cấm trên đúng project definition, WBS, network và activity liên quan. SAP cung cấp màn hình chi tiết trạng thái để kiểm tra các quyền nghiệp vụ này. [SAP Help: Status Overview in Transactions](https://help.sap.com/docs/SAP_ERP/01032ef9a74b4326998a66f9c408d6d2/1677bb53707db44ce10000000a174cb4.html)

**Nguyên tắc kiểm soát của bài:** chưa xác minh được một điều kiện thì ghi là “chờ xử lý”, không đổi thành “đã xong” để đạt tỷ lệ đóng dự án. Đây là cổng kiểm soát nghiệp vụ đề xuất, không phải khẳng định SAP tiêu chuẩn tự động chặn đóng khi có mọi loại giờ bị trả lại.

Một WBS có thể có quy trình kết thúc khác WBS khác. Khi đổi trạng thái ở cấp cha, phải kiểm tra tác động xuống cấp con; không suy từ nhãn ở project definition rằng tất cả đối tượng liên quan đã được kiểm tra.

## 2. Hồ sơ tối thiểu trước khi đề nghị đóng

Chốt phạm vi kiểm tra trước: mã dự án, danh sách WBS và đối tượng phụ thuộc, năm/kỳ, ngày hạch toán, tiền tệ và thời điểm lấy số. Không so một báo cáo lũy kế với một báo cáo chỉ lấy tháng hiện tại rồi kết luận sai lệch.

| Nhóm kiểm tra | Dữ liệu cần có | Điều kiện đạt trong bài |
|---|---|---|
| Phạm vi và nghiệm thu | Hợp đồng, thay đổi phạm vi, nghiệm thu từng WBS | Không còn đầu việc chưa có quyết định xử lý |
| Thời gian | Giờ thực làm, được duyệt, bị trả lại, đã chuyển sang phân hệ đích | Mọi dòng bị trả lại đã được sửa/giải trình và có kết quả duyệt |
| Chi phí | Chứng từ FI/CO/MM, thời gian chuyển sang kế toán, khoản trích trước và hoàn nhập | Đủ chi phí theo kỳ; không ghi lặp khi duyệt bổ sung |
| Mua hàng | PR/PO, nghiệm thu dịch vụ, hóa đơn nhà cung cấp, phần cam kết còn lại | Nghĩa vụ thực tế được ghi đủ; phần không thực hiện được giải phóng hợp lệ |
| Quyết toán | Đối tượng gửi/nhận, tỷ lệ, hiệu lực, phạm vi chi phí, kỳ chạy | Đúng cấu hình được phê duyệt, có chứng từ và số dư đối chiếu |
| Bán hàng và công nợ | Nghiệm thu, hóa đơn, giảm giá, thanh toán, khoản phải thu mở | Hoàn tất chứng từ cần thiết; khoản còn phải thu có người theo dõi |
| Trạng thái | Trạng thái hệ thống/người dùng, nhật ký thay đổi | Không khóa mất nghiệp vụ còn cần thực hiện |

Danh sách ngoại lệ phải có một dòng cho mỗi vấn đề, không chỉ ghi “còn việc tài chính”. Ví dụ:

| Ngoại lệ | Đối tượng/chứng từ | Người xử lý | Bằng chứng kết thúc |
|---|---|---|---|
| Thiếu biên bản cho 3 giờ | PS-07 / WBS-20 / TS-20 | Người khai giờ và người duyệt | Tham chiếu hồ sơ bổ sung, TS-20R và kết quả duyệt |
| Còn phần dịch vụ không thực hiện | WBS-20 / dòng PO liên quan trong bản sao | Mua hàng và chủ dự án | Quyết định đóng phần còn lại, cam kết về 0 |
| Chưa có đối tượng nhận hợp lệ | WBS cần quyết toán | Controller | Quy tắc có hiệu lực, chạy thử đạt, chứng từ thực tế |
| Khách chưa trả hết | KH-07 / INV-20 | Kế toán công nợ | Số dư mở được xác nhận và kế hoạch thu hồi |

Không có ngày hết hạn hay người xử lý thì ngoại lệ vẫn chưa được kiểm soát.

## 3. Giờ công bị trả lại: sửa hồ sơ, không tạo thêm công việc

### 3.1. Tách bốn trạng thái dữ liệu

Một dòng ghi thời gian cần được theo dõi ít nhất qua bốn câu hỏi:

1. Người lao động đã thực làm bao nhiêu giờ?
2. Bao nhiêu giờ đã được người có quyền duyệt?
3. Bao nhiêu giờ đã chuyển thành xác nhận/chi phí ở phân hệ đích?
4. Bao nhiêu giờ đã được khách nghiệm thu để tính phí theo hợp đồng?

Bốn con số có thể khác nhau. Duyệt nội bộ không đồng nghĩa khách nghiệm thu. Dòng bị trả lại vì thiếu hồ sơ cũng không chứng minh rằng thời gian đó chưa từng phát sinh.

Trong quy trình CATS có phê duyệt, dòng bị từ chối có thể được sửa rồi gửi lại; nếu nội dung ghi nhận đúng, có thể gửi duyệt lại theo cách được hệ thống hỗ trợ. Cần xem lý do từ chối và lưu dấu vết xử lý thay vì tạo một dòng giờ mới không liên kết với dòng cũ. [SAP Help: Changing Rejected Records](https://help.sap.com/docs/help/aedd6643e86b4598b779f8e0a5365ba3/29e3e353a53d424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=604+HRSP+K4)

### 3.2. Trình tự xử lý đề xuất

- Lọc các dòng chưa gửi, chờ duyệt, bị trả lại và chuyển dữ liệu lỗi theo đúng nhân viên, ngày làm, WBS.
- Đọc lý do trả lại. Phân biệt thiếu chứng từ với sai số giờ, sai WBS hoặc trùng dữ liệu.
- Bổ sung hồ sơ hoặc sửa dòng bằng quy trình hợp lệ. Nếu sửa đối tượng nhận, phải đối chiếu cả ảnh hưởng chi phí cũ và mới.
- Gửi lại người duyệt; kiểm tra trạng thái sau duyệt.
- Kiểm tra riêng việc chuyển sang phân hệ đích và chứng từ được tạo. “Đã duyệt” chưa phải “đã ghi đủ chi phí”.
- Đối chiếu giờ trước/sau, chứng từ gốc, bản sửa và chi phí trước khi cho qua cổng đóng.

SAP mô tả dữ liệu được duyệt đi vào bảng giao diện để chuyển tới các phân hệ đích. Vì vậy, việc kiểm tra kết quả chuyển dữ liệu là một bước riêng sau phê duyệt. [SAP Help: Example — Recording Working Times](https://help.sap.com/docs/ERP_HCM_SPV/d3bc4479e3344626be836c03a5c6962f/a6e0e353a53d424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=EHP8_HRSP_F8)

### 3.3. Áp dụng cho PS-07

Trong DV-07, hợp đồng HD-07 với KH-07 bằng VND, bỏ qua thuế:

- TS-10 ngày 25/06/2026: 12 giờ WBS-10, được duyệt đủ.
- TS-20 ngày 26/06/2026: 8 giờ WBS-20; 5 giờ được duyệt, 3 giờ bị trả lại do thiếu biên bản.
- Ngày 30/06, AC-06 chỉ nghiệm thu 12 giờ WBS-10 và 600.000 đồng chi hộ, hoãn toàn bộ WBS-20.
- Ngày 04/07, TS-20R duyệt bổ sung đúng 3 giờ của TS-20; không có giờ làm hay chi phí mới.
- Ngày 05/07, AC-07 nghiệm thu 8 giờ WBS-20 và INV-20 được lập. WBS-20 chỉ được nghiệm thu sau WBS-10.

Chi phí nội bộ là 400.000 đồng mỗi giờ thực làm, kể cả giờ phải sửa hồ sơ theo quy ước bài. Tháng 6 đã có 20 giờ thực làm, 17 giờ được duyệt, nhưng chỉ 12 giờ được khách nghiệm thu. Không đổi ngày làm của 3 giờ sang tháng 7 chỉ vì tháng 7 mới được duyệt.

Nếu bản sao SAP chỉ chuyển chi phí cho giờ đã duyệt và chưa ghi 3 giờ bị trả lại, phải mô phỏng khoản chi phí tháng 6 còn thiếu là:

**3 × 400.000 = 1.200.000 đồng.**

Có thể dùng khoản trích trước có tham chiếu TS-20 trong sổ mô phỏng, sau đó hoàn nhập/đối trừ khi chi phí chính thức được chuyển. Phải nêu rõ phương pháp, tài khoản mô phỏng và kỳ, không coi đây là cấu hình tự động có sẵn. Nếu chi phí đã ghi đủ từ trước thì không trích thêm. Khi chứng từ chuyển thực tế phát sinh trong tháng 7, phần hoàn nhập tương ứng phải tránh làm tăng chi phí ròng tháng 7 của bài.

Điều cần đạt là **chi phí tháng 6 đủ và chỉ ghi một lần**, không phải buộc mọi môi trường SAP dùng cùng một cơ chế ghi chi phí.

## 4. Cam kết mở: không xóa nghĩa vụ để làm đẹp báo cáo

Cam kết là phần giá trị còn dự kiến phải chi từ các nghiệp vụ như mua hàng. Nó không đồng nghĩa chi phí đã phát sinh và cũng không đồng nghĩa công nợ nhà cung cấp. SAP mô tả cam kết phát sinh từ PR/PO, được cập nhật khi có nghiệp vụ tiếp theo và giảm khi các nghĩa vụ được xử lý. Khi kiểm tra phải truy từ báo cáo CO về chứng từ MM. [SAP Help: Commitments Management (CO)](https://help.sap.com/docs/SAP_ERP/29e1b7170a344430b27643ca050d4247/68cfb9537cceb44ce10000000a174cb4.html?locale=en-US&version=6.17.latest)

Với mỗi dòng còn mở, xác định nhánh xử lý:

| Tình trạng thực tế | Cách xử lý nghiệp vụ | Không được làm |
|---|---|---|
| Dịch vụ đã thực hiện nhưng chưa ghi nhận | Kiểm tra nghiệm thu, ghi nhận hợp lệ và chi phí liên quan | Hủy phần đã thực hiện chỉ để giảm cam kết |
| Phần còn lại vẫn phải thực hiện | Giữ cam kết, giao người xử lý; chưa coi là hoàn tất toàn bộ | Ép về 0 khi nghĩa vụ còn tồn tại |
| Phần còn lại được thống nhất không thực hiện | Đóng/điều chỉnh phần còn lại theo quy trình mua hàng được duyệt | Giả lập nghiệm thu để chuyển hết thành chi phí |
| Có sai lệch giá, lượng hoặc hóa đơn | Đối chiếu lịch sử PO, dịch vụ, nhận hàng và hóa đơn | Gắn cờ hoàn tất mà không giải thích sai lệch |
| Báo cáo vẫn có cam kết sau xử lý | Kiểm tra ngày chốt, dòng phân bổ WBS và cơ chế cập nhật | Sửa trực tiếp số báo cáo |

Thời điểm giảm cam kết phụ thuộc luồng mua hàng, ví dụ nhận dịch vụ/nhận hàng có định giá hoặc hóa đơn đối với trường hợp không ghi chi phí tại nhận hàng. Không mặc định một cờ trên PO luôn đưa mọi loại cam kết về 0. [SAP Help: Commitment Costs in Cost Center Accounting](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880880.html)

### Bản sao kiểm soát WBS-20

Đơn vị dưới đây là triệu đồng. Đây là **bản sao thử nghiệm độc lập**, không cộng vào kết quả hợp đồng PS-07.

- Ngân sách: 10.
- Thực chi ban đầu: 3,6.
- Cam kết mở ban đầu: 4.
- Quy tắc mẫu: cảnh báo khi vượt 90%, chặn khi vượt 100%.
- Trong phép thử này, mức sử dụng = thực chi + cam kết mở; số khả dụng = ngân sách − mức sử dụng. Đây là công thức của bộ dữ liệu, không thay thế mọi cấu hình availability control.

Từ trạng thái ban đầu, nghiệm thu dịch vụ thuê ngoài 1,5 triệu thuộc cam kết 4 triệu. Sau đó đóng phần 2,5 triệu không còn thực hiện bằng quy trình mua hàng được phê duyệt.

| Mốc trong cùng nhánh | Thực chi | Cam kết mở | Mức sử dụng | Khả dụng |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4,0 | 7,6 | 2,4 |
| Sau nghiệm thu 1,5 | 5,1 | 2,5 | 7,6 | 2,4 |
| Sau giải phóng phần 2,5 | 5,1 | 0 | 5,1 | 4,9 |

Nghiệm thu 1,5 chuyển một phần nghĩa vụ thành thực chi, không tự tạo thêm 1,5 ngân sách. Giải phóng phần không thực hiện mới làm số khả dụng tăng 2,5. Không giảm thực chi 5,1 khi đóng phần cam kết còn lại.

Hai phép thử đơn bổ sung phải bắt đầu lại từ trạng thái ban đầu:

- Thêm 2: 3,6 + 4 + 2 = 9,6, tương đương 96%; có cảnh báo.
- Thêm 3: 3,6 + 4 + 3 = 10,6, tương đương 106%; phải chặn theo quy tắc mẫu.

Không nạp nối cả đơn 2 và đơn 3; không cộng chúng vào nhánh nghiệm thu 1,5.

## 5. Chi phí chưa quyết toán: đúng đối tượng nhận trước, số dư sau

Quyết toán dự án trong CO là phân bổ giá trị từ đối tượng tập hợp sang đối tượng nhận theo quy tắc. Nó không phải thu tiền khách hàng, trả nợ nhà cung cấp hay ký biên bản nghiệm thu.

SAP mô tả settlement rule xác định phần chi phí của đối tượng gửi chuyển tới đối tượng nhận nào. Tùy loại dự án có thể có quyết toán trực tiếp ra ngoài dự án hoặc nhiều cấp qua các đối tượng trung gian. Không áp dụng một cách máy móc quy tắc của dự án đầu tư cho dự án dịch vụ. [SAP Learning: Executing Period-End Closing Procedures](https://learning.sap.com/courses/discovering-the-basics-of-sap-s-4hana-project-system/executing-period-end-closing-activities_a362398a-e47c-45fd-b16f-39bce45fb32f)

### 5.1. Kiểm tra trước khi chạy

Controller cần xác minh:

1. **Đối tượng gửi:** WBS, network, order nào thực sự mang chi phí cần xử lý? Báo cáo tổng cây có thể che một số dư ở cấp thấp.
2. **Đối tượng nhận:** đúng loại và đúng mã theo cấu hình được phê duyệt; còn hiệu lực, nhận được giá trị ở kỳ cần chạy.
3. **Quy tắc phân bổ:** tỷ lệ hoặc số lượng/giá trị phân bổ, khoảng hiệu lực và loại quyết toán phù hợp.
4. **Phạm vi chi phí:** có nhóm chi phí nào không được quy tắc hiện tại bao phủ không?
5. **Kỳ và điều kiện tiền đề:** kỳ kế toán liên quan còn cho phép xử lý; các bước tính bổ sung hoặc đánh giá cần thiết của thiết kế đã hoàn tất.
6. **Cấu trúc quyết toán:** đối tượng nào quyết toán trực tiếp, đối tượng nào theo nhiều cấp, đối tượng nào được cấu hình không quyết toán.

Nếu thiết kế dự án khách hàng dùng results analysis tại billing element, phải kiểm tra thiết kế đó và trình tự tương ứng; không tự tạo settlement rule cho mọi WBS chỉ vì thấy chi phí. SAP phân biệt mô hình này với các cấu trúc quyết toán trực tiếp hoặc nhiều cấp khác. [SAP Learning: Executing Period-End Closing Procedures for Logistics Projects](https://learning.sap.com/courses/exploring-logistics-projects-in-sap-s-4hana/executing-period-end-closing-procedures)

### 5.2. Chạy thử và kiểm chứng

- Chạy mô phỏng/test run nếu chức năng trong môi trường hỗ trợ.
- Đọc đầy đủ nhật ký, gồm đối tượng bị bỏ qua, lỗi và cảnh báo. “Không có chứng từ” có thể do không có số dư, nhưng cũng có thể do chọn sai phạm vi.
- Sau khi điều kiện đã đạt và được phê duyệt trong bài tập, mô phỏng chạy thực tế.
- Đối chiếu giá trị ghi có đối tượng gửi với giá trị ghi nợ đối tượng nhận; xem tiền tệ và kỳ.
- Xác minh số dư cần quyết toán, không chỉ tổng chi phí lịch sử.
- Nếu có chi phí đến muộn, đánh giá ảnh hưởng trạng thái, xử lý và chạy bổ sung theo quy trình được phép.

Đóng trạng thái không tự sửa một receiver sai. Ngược lại, số dư về 0 do chuyển sai cost center vẫn là kết quả sai.

### 5.3. Quy tắc của bản sao nội bộ

Trong bản sao tập hợp chi phí nội bộ của DV-07, quy tắc mẫu chuyển **100% của 5,1 triệu về CC-20**:

| Chỉ tiêu mô phỏng | Giá trị triệu đồng |
|---|---:|
| Số dư chi phí cần quyết toán trước chạy | 5,1 |
| Giá trị chuyển theo quy tắc tới CC-20 | 5,1 |
| Số dư cần quyết toán còn lại | 0 |

Đây là receiver do đề bài chỉ định cho **bản sao nội bộ**, không phải khuyến nghị quyết toán doanh thu/chi phí của mọi dự án khách hàng về CC-20. Không chuyển khoản phải thu của KH-07 sang CC-20.

Số dư quyết toán bằng 0 không có nghĩa chi phí thực tế đã biến mất. Báo cáo chi phí gốc vẫn cần truy được các chứng từ 5,1; báo cáo sau quyết toán phải giải thích được phần ghi có và đối tượng nhận. Cũng không lấy số khả dụng ngân sách tính từ số dư ròng sau quyết toán để tự tăng khả năng chi tiêu: tiếp tục dùng đúng cơ sở availability control đã cấu hình.

## 6. Trình tự đề nghị nghiệm thu và đóng

### Cổng A — Hoàn tất thực hiện và nghiệm thu

Chủ dự án đối chiếu phạm vi, quan hệ phụ thuộc giữa các WBS và biên bản khách hàng. Dịch vụ chưa được nghiệm thu không tự trở thành doanh thu chỉ vì WBS được đánh dấu hoàn thành.

Nếu còn giờ bị trả lại hoặc việc chưa có kết luận, giữ ngoại lệ mở và chỉ xác nhận phần đã đủ căn cứ. Không để người lập hóa đơn tự thay người phê duyệt giờ hoặc người nghiệm thu.

### Cổng B — Chốt dữ liệu và nghĩa vụ

Kiểm tra đủ dữ liệu thời gian, chi phí, mua hàng và hóa đơn. Chốt theo thời điểm thống nhất của nhóm. Danh sách “cam kết = 0” phải truy được về từng dòng PO/PR, đồng thời xác minh không bỏ sót nghĩa vụ đã thực hiện nhưng chưa có hóa đơn.

Trong DV-07, chi phí ghi ở tháng phát sinh, không vốn hóa. Doanh thu ghi khi khách nghiệm thu, hóa đơn được lập sau đó. Đây là quy ước minh họa của tình huống, không phải chính sách kế toán bắt buộc.

### Cổng C — Chọn trạng thái hoàn thành kỹ thuật phù hợp

Chỉ sau khi xem giao dịch còn cần làm mới đề nghị TECO hoặc trạng thái tương ứng của giải pháp đang dùng. Tra danh sách nghiệp vụ được phép/bị cấm trên đúng đối tượng; kiểm thử trong bản sao rằng việc cần hoàn tất sau đó còn thực hiện được. Không đổi trạng thái trước rồi mới phát hiện đường xử lý giờ công hoặc chứng từ cần thiết đã bị khóa.

Nếu phải mở lại, cần người có quyền, lý do, phạm vi và bằng chứng; không âm thầm đổi qua lại để vượt kiểm soát.

### Cổng D — Hoàn tất xử lý tài chính và quyết toán

Xử lý các lỗi nguồn, chạy các bước đóng kỳ áp dụng cho thiết kế, kiểm tra receiver, quyết toán và đối chiếu lại số dư. Không dùng một chứng từ điều chỉnh tổng không có tham chiếu để che lỗi chuyển thời gian hoặc sai phân bổ mua hàng.

### Cổng E — Phê duyệt đóng và bàn giao công nợ

Trước khi đề nghị CLSD, xác minh không còn nghiệp vụ nào cần ghi lên đối tượng sẽ bị khóa. Nếu còn khả năng lập chứng từ giảm giá, hóa đơn bổ sung hoặc ghi chi phí muộn có tham chiếu WBS, phải quyết định cách xử lý hợp lệ trước khi đóng.

Khoản phải thu đã ghi nhận vẫn cần được theo dõi độc lập. “Còn nợ” không tự chứng minh dự án còn việc kỹ thuật; “đã đóng kỹ thuật” cũng không phải lý do xóa nợ. Việc có thể đóng trạng thái tài chính khi còn khoản phải thu cụ thể phải được xác minh trong thiết kế chứng từ và kiểm tra hệ thống của môi trường đó.

## 7. Bài thực hành DV-07

### 7.1. Đề bài

Dùng hai phạm vi tách biệt, không cộng số liệu:

**Phạm vi hợp đồng dịch vụ PS-07**

- WBS-10: tư vấn, 12 giờ TS-10 được duyệt trong tháng 6.
- WBS-20: triển khai, 8 giờ TS-20 thực làm tháng 6, chỉ 5 giờ được duyệt ban đầu; 3 giờ thiếu biên bản, đến TS-20R ngày 04/07 mới được duyệt bổ sung.
- Giá bán 1.000.000 đồng/giờ, chỉ giờ được duyệt và khách nghiệm thu mới được tính phí.
- Chi phí mỗi giờ thực làm 400.000 đồng. EX-07 ngày 28/06 gồm chi hộ WBS-10 là 600.000 được khách duyệt thu lại đúng giá và chi phí nội bộ WBS-20 là 400.000 tự chịu.
- AC-06 ngày 30/06 nghiệm thu WBS-10 cùng chi hộ; INV-10 lập ngày 02/07 cho AC-06.
- AC-07 và INV-20 ngày 05/07 nghiệm thu và lập hóa đơn 8 giờ WBS-20.
- PAY-07 ngày 08/07 thu 18.600.000: hết INV-10 và 6.000.000 của INV-20.
- CM-07 ngày 12/07 là giảm giá được hai bên duyệt, 500.000 cho INV-20. Trước đó tranh chấp giá không tự đảo nghiệm thu.
- Không đưa đề nghị thêm 2 giờ chưa duyệt vào bảng giờ.

**Phạm vi bản sao kiểm soát và tập hợp chi phí nội bộ**

- WBS-20 ngân sách 10 triệu, thực chi ban đầu 3,6, cam kết mở 4.
- Nghiệm thu 1,5 trên cam kết 4, sau đó giải phóng phần 2,5 không thực hiện.
- Quy tắc mẫu của bản sao nội bộ quyết toán 100% của 5,1 về CC-20.

Yêu cầu:

1. Tại ngày 30/06, nêu vì sao không được coi toàn bộ PS-07 đã hoàn tất chỉ vì AC-06 được ký.
2. Lập cầu nối giữa giờ thực làm, giờ được duyệt, giờ nghiệm thu và chi phí tháng 6. Nêu cách mô phỏng nếu chi phí 3 giờ chưa chuyển sang CO.
3. Xác định thay đổi do TS-20R và chứng minh không tăng tổng giờ/chi phí.
4. Tính cam kết, thực chi và khả dụng ở từng mốc của bản sao; chỉ ra lúc nào cam kết mới về 0.
5. Nêu bằng chứng để chấp nhận kết quả quyết toán 5,1 về CC-20.
6. Xác định khoản phải thu sau CM-07 và quyết định ai tiếp tục theo dõi khi kết thúc kỹ thuật.
7. Viết kết luận gồm ba phần: việc đã xong, ngoại lệ còn mở, điều kiện được đề nghị đóng. Không khẳng định hệ thống cho phép CLSD khi chưa kiểm thử quyền nghiệp vụ của trạng thái.

## 8. Tự đối chiếu sau khi làm bài

### 8.1. Đúng kỳ và không nhân đôi giờ

Ngày 30/06, WBS-20 chưa được khách nghiệm thu và còn 3 giờ bị trả lại; không đủ căn cứ kết luận đã hoàn tất toàn bộ dự án.

Chi phí tháng 6:

- Công lao động: 20 × 400.000 = 8.000.000.
- Chi hộ và chi phí nội bộ khác: 600.000 + 400.000 = 1.000.000.
- Tổng: **9.000.000 đồng**.

Theo WBS: WBS-10 là 12 × 400.000 + 600.000 = **5.400.000**; WBS-20 là 8 × 400.000 + 400.000 = **3.600.000**.

Nếu mới có chi phí 17 giờ được duyệt, phần đã phản ánh cùng EX-07 là 6.800.000 + 1.000.000 = 7.800.000; còn thiếu 1.200.000 của 3 giờ. Kiểm tra thực tế trước khi mô phỏng bổ sung.

TS-20R làm số giờ được duyệt tăng từ 17 lên 20, nhưng tổng giờ thực làm vẫn là 20. Không ghi lại 3 giờ thành một lần làm mới; không tăng chi phí dự án từ 9 lên 10,2 triệu.

### 8.2. Nghiệm thu, hóa đơn và công nợ không thay nhau

Tháng 6, doanh thu theo quy ước bài là 12.000.000 tiền công WBS-10 + 600.000 chi hộ = **12.600.000**. Hóa đơn tháng 6 bằng 0; khoản đã nghiệm thu chưa lập hóa đơn là 12.600.000.

INV-10 ngày 02/07 chuyển khoản đã ghi nhận sang phải thu, không ghi thêm lần nữa 12,6 triệu doanh thu. Đến 05/07, WBS-20 được nghiệm thu 8.000.000; ngày 12/07 giảm giá 500.000 nên doanh thu thuần tháng 7 là **7.500.000**.

Sau PAY-07 và CM-07, INV-20 còn:

**8.000.000 − 6.000.000 − 500.000 = 1.500.000 đồng.**

Đây vẫn là phải thu, không phải chi phí chưa quyết toán trên WBS. Giao kế toán công nợ theo dõi, lưu liên kết INV-20, PAY-07, CM-07 và xác nhận số dư.

Các mốc kiểm tra báo cáo hợp đồng: doanh thu cả dự án 20,1 triệu, chi phí 9 triệu, lãi gộp 11,1 triệu; phải thu cuối cùng 1,5 triệu. Không cộng số dư cuối tháng 6 với số dư cuối tháng 7. Không thêm 1,5 triệu nghiệm thu thuê ngoài của bản sao kiểm soát vào báo cáo này.

### 8.3. Bản sao cam kết và quyết toán

Sau nghiệm thu thuê ngoài: thực chi **5,1**, cam kết **2,5**, khả dụng **2,4** triệu. Sau đóng phần không thực hiện: thực chi **5,1**, cam kết **0**, khả dụng **4,9** triệu.

Kết quả quyết toán chỉ đạt khi có đủ:

- Quy tắc hiệu lực: đối tượng gửi của bản sao, receiver CC-20, 100%.
- Nhật ký không còn lỗi chưa xử lý; đúng phạm vi và kỳ.
- Giá trị chuyển 5,1 triệu truy được từ gửi sang nhận.
- Số dư cần quyết toán về 0 và không còn cam kết.
- Giờ bị trả lại đã có kết quả xử lý; không còn chi phí nguồn bị bỏ sót.

Không lấy số dư quyết toán bằng 0 để kết luận phải thu 1,5 triệu đã được thanh toán.

## 9. Các lỗi dễ làm dự án đóng sai

| Dấu hiệu | Sai lầm thường gặp | Cách kiểm chứng |
|---|---|---|
| Toàn dự án “hoàn tất” sau AC-06 | Dùng nghiệm thu WBS-10 thay cho nghiệm thu toàn bộ | Truy từng WBS và quan hệ phụ thuộc; WBS-20 còn hoãn |
| Giờ được duyệt tăng thêm 3 | Ghi thêm 3 giờ làm mới vào tháng 7 | Đối chiếu TS-20 và TS-20R, tổng giờ thực làm vẫn 20 |
| Tổng chi phí chỉ 7,8 triệu | Bỏ chi phí giờ bị trả lại | Kiểm tra 1,2 triệu chưa chuyển hoặc khoản mô phỏng tương ứng |
| Tổng chi phí 10,2 triệu | Cộng chi phí 3 giờ lần nữa sau khi đã ghi đủ | Kiểm tra chứng từ chính thức và hoàn nhập/đối trừ |
| Cam kết mất nhưng không có giải trình | Đóng PO để vượt cổng kiểm soát | Xem nghĩa vụ còn thực, quyết định đóng và lịch sử chứng từ |
| Khả dụng tăng ngay khi nghiệm thu 1,5 | Chỉ giảm cam kết, quên tăng thực chi | Đối chiếu tổng mức sử dụng vẫn là 7,6 trước khi giải phóng phần còn lại |
| Quyết toán thành công nhưng receiver sai | Chỉ nhìn thông báo hoàn tất | Đọc quy tắc và dòng ghi nhận của CC-20 |
| Báo cáo dự án lãi tăng sau quyết toán | Nhầm số dư ròng với chi phí lịch sử | Trình bày riêng chi phí gốc, quyết toán và kết quả kinh doanh |
| Còn phải thu nên tự giảm doanh thu | Xem tranh chấp là giảm giá đã duyệt | Chỉ CM-07 được hai bên duyệt mới giảm 500.000 theo bài |
| Đã CLSD nhưng còn cần chứng từ | Đóng trước khi đánh giá nghiệp vụ tiếp theo | Kiểm thử trạng thái và có quy trình mở lại được phê duyệt nếu cần |

## 10. Mẫu kết luận đóng dự án

Có thể dùng mẫu ngắn sau trong hồ sơ kiểm soát; điền bằng dữ liệu đã kiểm chứng:

> **Phạm vi:** dự án …, các WBS …, kỳ …, thời điểm lấy số …, tiền tệ …  
> **Thực hiện/nghiệm thu:** biên bản …; công việc còn lại …  
> **Giờ công:** thực làm …, duyệt …, bị trả lại chưa xử lý …, lỗi chuyển dữ liệu …  
> **Chi phí và cam kết:** chi phí gốc …; khoản mô phỏng/trích trước …; cam kết còn …; chứng từ đóng phần không thực hiện …  
> **Quyết toán:** receiver …; quy tắc …; chứng từ …; số dư cần quyết toán …  
> **Bán hàng/công nợ:** chứng từ còn cần lập …; phải thu mở …; người tiếp tục theo dõi …  
> **Trạng thái:** hiện tại …; trạng thái đề nghị …; nghiệp vụ còn cần được phép …  
> **Kết luận:** đủ điều kiện / chờ xử lý, lý do …; người duyệt …; hạn hoàn tất …

Một hồ sơ tốt không cần che việc còn mở. Nó chứng minh phần nào đã hoàn tất, phần nào đang được quản lý và vì sao việc đổi trạng thái sẽ không bỏ sót nghĩa vụ, dữ liệu hay công nợ.

