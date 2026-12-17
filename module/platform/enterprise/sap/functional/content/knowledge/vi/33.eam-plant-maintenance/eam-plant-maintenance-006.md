# Truy notification đến lệnh bảo trì, đặt vật tư, mua dịch vụ và xác nhận thời gian thực hiện

## 1. Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, bảo trì phải được kiểm chứng đồng thời theo hồ sơ kỹ thuật, vật tư, mua hàng và chi phí. Bài này thuộc chương **Quản lý bảo trì SAP EAM/PM**, tập trung vào chuỗi từ thông báo bảo trì đến lệnh thực hiện, dự trữ phụ tùng, nghiệm thu dịch vụ và xác nhận công thực tế.

Sau bài học, người học có thể:

- Truy từ một notification đến đúng lệnh và đối tượng kỹ thuật, rồi quay lại từ chứng từ phát sinh.
- Phân biệt dự trữ vật tư với xuất kho, đơn mua với nghiệm thu và thời gian dừng máy với công lao động.
- Đối chiếu vật tư xuất, vật tư trả, công nội bộ và dịch vụ mua ngoài trên cùng lệnh.
- Phát hiện việc ghi thiếu, ghi trùng hoặc gán nhầm đối tượng chi phí trước khi quyết toán.
- Giải thích vì sao hoàn tất kỹ thuật chưa đồng nghĩa đóng nghiệp vụ.

Đây là tài liệu và bài tập trên dữ liệu giả lập NM01, tháng 06/2026, giờ Việt Nam. Không thực hiện thao tác trên hệ thống thật. Các mã BT-22, PM-22, EQ-01, FL-01 và CC-01 là định danh bài tập; khi thực hành trên bản sao SAP, lưu ánh xạ với số chứng từ thực do hệ thống cấp.

## 2. Bản đồ chứng từ cần theo dõi

```text
Thiết bị EQ-01 tại vị trí FL-01
        |
Thông báo BT-22
        |
Lệnh bảo trì PM-22 + công đoạn + quy tắc quyết toán về CC-01
        |
        +-- Phụ tùng tồn kho --> Reservation --> Xuất 2 --> Trả 1
        |
        +-- Công nội bộ ------> Xác nhận 1,5 giờ
        |
        +-- Dịch vụ mua ngoài -> PR -> PO -> Nghiệm thu -> Hóa đơn
        |
Đối chiếu chi phí, quyết toán và đóng nghiệp vụ
```

**Notification** ghi nhận nhu cầu, hiện tượng, đối tượng kỹ thuật và kết quả xử lý. **Maintenance order** tổ chức nguồn lực, công đoạn và tập hợp chi phí thực hiện. Một hồ sơ kiểm tra phải giữ được liên kết giữa hai đối tượng; không chỉ tìm chúng bằng đoạn mô tả giống nhau.

Quy trình chuẩn SAP bao gồm kiểm tra nguồn lực, phát hành lệnh, thực hiện, xác nhận công và ghi nhận kết quả kỹ thuật. Việc hoàn tất lệnh và notification có thể được xử lý riêng hoặc cùng nhau tùy quy trình. Vì vậy, sau thao tác hoàn tất phải kiểm tra trạng thái của từng hồ sơ, không suy từ trạng thái của hồ sơ còn lại. [SAP Learning: Standard Process](https://learning.sap.com/courses/discovering-sap-enterprise-asset-management/explaining-steps-and-elements-of-the-standard-process_fe06590f-31b3-4dff-8b48-c0357bb0eecd)

### 2.1. Các đối tượng không được dùng thay nhau

| Đối tượng | Câu hỏi được trả lời | Chưa chứng minh được điều gì? |
|---|---|---|
| Notification | Thiết bị nào cần bảo trì, yêu cầu gì, hiện tượng nào? | Chưa chứng minh đã xuất vật tư hoặc phát sinh công |
| Lệnh và công đoạn | Ai thực hiện, cần nguồn lực nào, chi phí tập hợp ở đâu? | Chưa chứng minh công việc đã diễn ra |
| Reservation | Lệnh dự kiến cần vật tư nào, lượng bao nhiêu, khi nào? | Chưa chứng minh kho đã xuất |
| Chứng từ vật tư | Vật tư nào thực sự xuất hoặc trả, vào đối tượng nào? | Chưa chứng minh công lao động hoặc nghiệm thu dịch vụ |
| PR và PO | Nhu cầu mua và nghĩa vụ mua đã được xử lý đến đâu? | Chưa chứng minh nhà cung cấp đã làm xong |
| Nghiệm thu dịch vụ | Khối lượng dịch vụ nào đã được kiểm tra và chấp nhận? | Chưa chứng minh hóa đơn đã được thanh toán |
| Xác nhận thời gian | Công thực tế đã ghi cho công đoạn nào? | Chưa tự chứng minh đầy đủ kết quả kỹ thuật |
| Chứng từ quyết toán | Chi phí đã được chuyển đến đối tượng nhận nào? | Chưa thay cho toàn bộ hồ sơ thực hiện |

## 3. Chốt điều kiện hệ thống trước khi thực hành

Không dùng một chuỗi màn hình cố định cho mọi hệ thống. Trước bài thử, ghi rõ:

1. Phiên bản và hình thức triển khai SAP, ứng dụng hoặc giao dịch được phép dùng.
2. Loại notification, loại lệnh, nhà máy bảo trì và nhóm lập kế hoạch.
3. Quan hệ EQ-01 với FL-01 tại thời điểm công việc.
4. Work center, cost center cung cấp hoạt động, activity type và đơn giá công có hiệu lực.
5. Phụ tùng có quản lý tồn kho hay mua trực tiếp cho lệnh; đơn vị tính và giá dùng trong bài thử.
6. Cách mua dịch vụ: dịch vụ truyền thống, lean service hay external operation được cấu hình.
7. Điều kiện phát hành, kiểm tra vật tư, quyền xác nhận, quyền nghiệm thu và giới hạn trạng thái.
8. Quy tắc quyết toán và đối tượng nhận CC-01.

Các mục trên là danh sách kiểm tra cấu hình và dữ liệu chủ, không phải yêu cầu thay đổi cấu hình đang vận hành. Nếu bản sao chưa có đối tượng cần thiết, ghi thiếu sót và yêu cầu người phụ trách chuẩn bị.

### 3.1. Tách nhánh mua dịch vụ ngay từ đầu

Không ghép các bước của nhiều mô hình thành một quy trình giả định. Với dịch vụ được ghi bằng **Service Entry Sheet**, hồ sơ nghiệm thu phải tham chiếu PO tương ứng và đi qua bước chấp nhận theo quy trình. Với external operation, chứng từ xác nhận và điều kiện hoàn tất có thể khác. SAP mô tả riêng các cách tổ chức công việc bảo trì thuê ngoài và trạng thái liên quan. [SAP Help: Organizing External Maintenance Work](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/59d6984797b141a496745e5205b56602.html?locale=en)

Trong bài này, chọn nhánh nghiệm thu dịch vụ mà môi trường thử hỗ trợ, ghi tên nhánh trong báo cáo và truy đầy đủ đến PM-22. Không tạo thêm một chi phí công nội bộ cho chính khoản dịch vụ mua ngoài 250.000 đồng.

## 4. Truy từ BT-22 đến PM-22

### 4.1. Kiểm tra dữ liệu đầu vào

Dữ liệu dẫn đến nhu cầu bảo trì:

| Dữ kiện | Giá trị trong tình huống |
|---|---|
| Thiết bị / vị trí chức năng | EQ-01 / FL-01 |
| Mốc bảo dưỡng | 2.000 giờ |
| Số đo trước | 1.995 giờ |
| Số đo mới | 2.001 giờ, đo lúc 16:00 ngày 21/06/2026 |
| Thời điểm nhập bù số đo | 08:00 ngày 22/06/2026 |
| Lượt kiểm tra cuối 21/06 | Chỉ thấy 1.995 giờ |
| Lượt kiểm tra 08:15 ngày 22/06 | Thấy số đo mới, xác định đã đến hạn |
| Thông báo / lệnh | BT-22 / PM-22 |

Phân biệt **giờ đo**, **giờ ghi vào hệ thống** và **giờ kiểm tra điều kiện**. Không kết luận lượt kiểm tra cuối 21/06 bị lỗi chỉ vì số đo mới mang ngày 21/06; ở lượt đó dữ liệu chưa được nhập. Bài này nhận BT-22 làm đầu vào truy vết, không giả định việc nhập số đo luôn tự tạo notification hoặc lệnh trên mọi cấu hình.

### 4.2. Các bước kiểm chứng liên kết

1. Mở BT-22 trong bản sao được phép dùng, ghi đối tượng kỹ thuật và nội dung yêu cầu.
2. Từ liên kết lệnh của notification, tìm PM-22; nếu hệ thống chưa có liên kết thì dừng đối chiếu, không tự gán chỉ vì mô tả giống nhau.
3. Mở PM-22, kiểm tra lại notification tham chiếu, EQ-01, FL-01 và tổ chức bảo trì.
4. Kiểm tra các công đoạn có đủ phần chuẩn bị, thực hiện và dịch vụ theo phạm vi đã duyệt.
5. Kiểm tra quy tắc quyết toán nhận về CC-01. Phân biệt CC-01 nhận chi phí với cost center cung cấp công nội bộ.
6. Lưu bằng chứng truy ngược từ PM-22 về BT-22 và từ chứng từ chi phí về PM-22.

Nếu hệ thống cho phép nhiều notification trên một lệnh hoặc nhiều đối tượng trong danh sách đối tượng, ghi rõ vai trò của BT-22 và EQ-01. Không mở rộng phạm vi kiểm tra sang các notification không liên quan.

## 5. Đặt vật tư: từ nhu cầu đến xuất và trả

### 5.1. Nhận diện đúng loại nhu cầu

Đối với phụ tùng đã quản lý trong kho, thành phần của lệnh thường dẫn đến reservation. Đối với vật tư mua trực tiếp hoặc dịch vụ, quá trình xử lý có thể sinh purchase requisition. Thời điểm sinh reservation/PR phụ thuộc thiết lập xử lý lệnh; cần đọc số tham chiếu thực tế thay vì mặc định luôn sinh ngay khi lưu. [SAP Help: Creating Reservations and Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2dfa044a255f49e89a3050daf3c61c11/b4326437a3b742f7bef8aad480e45770.html)

Trong nhánh PM-22:

- Đặt trước **2 phụ tùng**, đơn giá bài tập **150.000 đồng/chiếc**.
- Kiểm tra vật tư, nhà máy, kho, đơn vị tính, ngày cần và công đoạn nhận.
- Kiểm tra reservation gắn đúng PM-22.
- Chỉ coi vật tư đã tiêu dùng khi có chứng từ xuất thực tế.
- Xuất 2 rồi trả lại 1; giữ tham chiếu giữa phiếu trả và lần xuất liên quan.

Phát hành lệnh là điểm kiểm soát quan trọng để vật tư và hoạt động thực hiện được xử lý theo quy trình. Cần kiểm tra kết quả availability check và thiếu hụt thực tế; có reservation không đồng nghĩa chắc chắn còn hàng khả dụng. [SAP Learning: Checking and Releasing Orders](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/checking-and-releasing-orders_e31cefac-b531-4921-880a-9d3336939d7d)

### 5.2. Nhật ký vật tư tối thiểu

| Sự kiện | Số lượng | Giá trị bài tập | Bằng chứng cần giữ |
|---|---:|---:|---|
| Dự trữ cho PM-22 | 2 chiếc | Không ghi chi phí thực tế chỉ vì dự trữ | Reservation và dòng thành phần |
| Xuất cho PM-22 | 2 chiếc | Tăng chi phí vật tư 300.000 | Chứng từ xuất, dòng lệnh và tham chiếu |
| Trả lại kho | 1 chiếc | Giảm chi phí vật tư 150.000 | Chứng từ trả, liên kết với lần xuất |
| Tiêu dùng ròng | 1 chiếc | Chi phí vật tư ròng 150.000 | Tổng hợp xuất trừ trả |

Phiếu trả hàng chưa dùng khác với hủy chứng từ xuất sai. Nếu xuất thực tế 2 nhưng chỉ dùng 1, ghi nhận sự kiện trả 1 theo quy trình. Nếu ngay từ đầu nhập sai lệnh hoặc sai số lượng, phải xử lý chứng từ sai bằng chức năng được phép và bảo toàn dấu vết. Không sửa số liệu báo cáo để che sai sót.

Đừng mặc định số dư reservation sẽ luôn tự thay đổi theo cùng một cách sau xác nhận cuối hoặc hoàn tất kỹ thuật. Kiểm tra trạng thái dòng, lượng đã rút và lượng còn mở trên môi trường thử. SAP có tùy chọn kiểm soát thời điểm xóa nhu cầu reservation khi xác nhận cuối; hành vi phụ thuộc cấu hình. [SAP Learning: Confirmation and Completion](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/confirmation-and-completion_be5dacb6-c120-43a0-bd65-96546c638861)

## 6. Mua và nghiệm thu dịch vụ ngoài

Chuỗi kiểm tra phải đi qua từng chứng từ, không chỉ dừng ở số tiền trên lệnh:

| Điểm kiểm tra | Nội dung cần xác minh |
|---|---|
| Công đoạn dịch vụ trên PM-22 | Phạm vi công việc, giá trị dự kiến, cách mua được hỗ trợ |
| Purchase requisition | Dòng nhu cầu đúng lệnh và đúng dịch vụ |
| Purchase order | Đúng nhà cung cấp trong bản sao, giá trị và điều kiện; account assignment truy về PM-22 |
| Chứng từ nghiệm thu | Dịch vụ thực sự hoàn thành và được chấp nhận; tham chiếu đúng PO/dòng |
| Hóa đơn | Khớp PO và nghiệm thu, không lặp tham chiếu, không tăng chi phí lần thứ hai |
| Tình trạng mua hàng | Cam kết và phần còn mở được kiểm tra trước đóng nghiệp vụ |

Đối với Service Entry Sheet, việc ghi nhận dịch vụ đã làm dựa trên PO; cần phân biệt lúc lập bản ghi với lúc được chấp nhận. SAP mô tả bước chấp nhận là điều kiện quan trọng trong quy trình ghi nhận dịch vụ. [SAP Help: Entry of Services Performed](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/0ad9bb53707db44ce10000000a174cb4.html)

### 6.1. Thứ tự đặc biệt của PM-22

Tình huống quy định dịch vụ **250.000 đồng được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ**. Khi thiết kế bài thử:

- Lưu trạng thái PM-22 tại thời điểm hoàn tất kỹ thuật.
- Sau đó ghi nhận và chấp nhận dịch vụ theo nhánh được hỗ trợ.
- Kiểm tra chứng từ chi phí dịch vụ đã vào PM-22.
- Hoàn tất đối chiếu tài chính trước khi đóng nghiệp vụ.

Hoàn tất kỹ thuật không tự bảo đảm rằng mọi chi phí đến sau đã bị chặn. Tài liệu SAP về technical completion nêu rằng lệnh vẫn có thể nhận chi phí, chẳng hạn hóa đơn đến sau; giới hạn giao dịch còn phụ thuộc trạng thái và thiết lập. Điều này không có nghĩa mọi kiểu nghiệm thu sau TECO đều được phép trong mọi hệ thống. [SAP Help: Technical Completion of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/bac9b65334e6b54ce10000000a174cb4.html)

Nếu nghiệm thu bị chặn sau TECO trong bản sao, lưu thông báo lỗi và trình người phụ trách quy trình xác nhận cách xử lý được duyệt. Không lách quyền hoặc đổi ngày chứng từ để giả lập thành công.

### 6.2. Không đếm đôi dịch vụ

Trong nhánh bài tập, nếu nghiệm thu đã ghi nhận chi phí 250.000 đồng, hóa đơn đúng cùng khối lượng và giá không làm tổng chi phí dịch vụ thành 500.000 đồng. Hãy đối chiếu các dòng bút toán để xác định khoản chi phí đã được ghi khi nào và hóa đơn đang thanh toán nghĩa vụ nào.

SAP phân biệt thời điểm phát sinh actual cost theo nghiệp vụ và cách xử lý dịch vụ; hóa đơn còn có thể cập nhật chênh lệch giá phù hợp. Vì vậy, ngoài bài tập khớp giá này, không kết luận mọi hóa đơn đều không ảnh hưởng chi phí. [SAP Help: Analyzing Costs and Settling the Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/2d32b8ac5466449285b667cf8a02e0d5.html?locale=en-US)

## 7. Xác nhận công: 1,5 giờ không phải 1 giờ dừng máy

### 7.1. Dữ kiện thực hiện

PM-22 được bố trí trong khoảng dừng đã duyệt **12:00–13:00 ngày 22/06/2026**. Công nội bộ thực tế là **1,5 giờ × 200.000 đồng/giờ**, trong đó **30 phút chuẩn bị nằm ngoài giờ dừng máy**.

Cần ghi nhận riêng:

| Đại lượng | Giá trị hoặc cách sử dụng |
|---|---|
| Cửa sổ dừng máy được duyệt | 1 giờ, 12:00–13:00 |
| Công nội bộ để tính chi phí | 1,5 giờ |
| Phần chuẩn bị ngoài cửa sổ dừng máy | 0,5 giờ |
| Đơn giá hoạt động | 200.000 đồng/giờ |
| Chi phí công | 300.000 đồng |

Không tự gán một giờ bắt đầu chuẩn bị khi dữ liệu chưa cung cấp. Ghi nhận thời điểm thực tế có bằng chứng trong bản sao hoặc để trường tương ứng trong biểu mẫu thu thập dữ liệu. Không kéo dài thời gian dừng máy thành 1,5 giờ chỉ để khớp công.

### 7.2. Trường cần kiểm tra trên xác nhận

- Lệnh, công đoạn và nhân sự/nhóm thực hiện theo mô hình được hỗ trợ.
- Actual work và đơn vị giờ; không nhầm 1,5 giờ với 1 giờ 5 phút.
- Ngày thực hiện, giờ bắt đầu/kết thúc nếu được quản lý, ngày ghi sổ và thời điểm nhập.
- Work center, activity type và nguồn đơn giá dùng để định giá.
- Công còn lại và cờ xác nhận cuối theo tình trạng thực tế.
- Nội dung công việc, kết quả kỹ thuật và số xác nhận để truy hồi.

Ứng dụng thực hiện bảo trì có thể cho ghi actual work, remaining work và final confirmation. Xác nhận cuối dùng để thể hiện công đoạn đã hoàn tất, không phải lý do để chép thời gian kế hoạch sang thực tế mà không kiểm tra. [SAP Help: Execute Maintenance Order](https://help.sap.com/docs/s4hana-cloud-best-practices/improvement-maintenance-4vt-vn/execute-maintenance-order?locale=en-US&state=PRODUCTION&version=2608)

Nếu chia công chuẩn bị và công tại máy thành các công đoạn hoặc nhiều xác nhận, tổng công vẫn phải bằng 1,5 giờ. Không ghi thêm một xác nhận tổng 1,5 giờ sau khi các xác nhận thành phần đã hạch toán đủ. Nếu nhập sai, dùng chức năng hủy/đảo được phép, giữ số xác nhận gốc và số thay thế trong bảng đối chiếu.

## 8. Đọc chi phí và phân biệt trạng thái hoàn tất

### 8.1. Ba lớp kiểm tra

1. **Thực hiện:** vật tư đã xuất/trả, công đã xác nhận, dịch vụ đã được chấp nhận.
2. **Tài chính:** các chứng từ tương ứng đã tạo đúng chi phí trên PM-22; không thiếu và không trùng.
3. **Quyết toán:** chi phí từ PM-22 đã chuyển về CC-01 theo quy tắc được duyệt.

Chi phí thực tế trên lệnh có thể phát sinh từ xuất vật tư, xác nhận thời gian và nghiệm thu dịch vụ; kế hoạch hoặc cam kết mua không tự thay thế actual cost. [SAP Help: Costs in Maintenance Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2dfa044a255f49e89a3050daf3c61c11/c2a6395540104fa29db5295cfbd1e17c.html)

### 8.2. Trạng thái không thay cho kiểm tra chứng từ

| Mốc | Điều phải chứng minh trong bài |
|---|---|
| Lệnh được phát hành | Đủ điều kiện thực hiện theo quy trình và nguồn lực đã được kiểm tra |
| Công đoạn được xác nhận cuối | Công thực tế và kết quả thực hiện đã ghi đầy đủ |
| Hoàn tất kỹ thuật, thường hiển thị TECO | Phạm vi kỹ thuật được xác nhận hoàn tất; còn phải kiểm tra dịch vụ đến sau theo đề |
| Quyết toán | Đúng CC-01, đúng kỳ và đúng số tiền; đọc cả kết quả chạy và chứng từ |
| Đóng nghiệp vụ, thường hiển thị CLSD | Không còn chi phí cần ghi bổ sung và các điều kiện tài chính đã được kiểm tra |

Trong quy trình reactive maintenance được SAP mô tả, người phụ trách phân tích chi phí, kiểm tra PO/hóa đơn còn mở và quyết toán trước khi chuyển lệnh sang Completed (Business). [SAP Help: Overview of Reactive Maintenance](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2dfa044a255f49e89a3050daf3c61c11/7adc75d41b3149a694f8d0ca8dea820c.html?locale=en-US&version=2608.500)

Không cộng chi phí PM-22 vào MO-06 đã chốt giá thành. Trong bài tập, đối tượng nhận là CC-01, không phải lệnh sản xuất. Quyết toán chuyển chi phí đi, không tạo thêm một lần tiêu dùng phụ tùng, công hoặc dịch vụ. Cơ chế SAP tập hợp chi phí trên lệnh rồi chuyển đến đối tượng nhận được trình bày trong quy trình đóng kỳ lệnh bảo trì. [SAP Learning: Period-End Closing Maintenance Orders](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-asset-management/explaining-period-end-closing-maintenance-orders-bf7-_ffb678d5-4ed4-49fe-aac1-2fd5ac6fc4c5)

## 9. Bài thực hành NM-06: lập gói bằng chứng cho PM-22

### 9.1. Đề bài

Sử dụng riêng nhánh bảo trì của nhà máy NM01. Bỏ qua thuế. Không cộng chi phí từ lắp ráp, phối trộn hoặc kho thành phẩm.

Bạn được giao hồ sơ EQ-01 tại FL-01, mốc bảo dưỡng 2.000 giờ. Số đo trước là 1.995; số đo 2.001 tại 16:00 ngày 21/06 được nhập bù 08:00 ngày 22/06. Lượt cuối ngày 21/06 chỉ thấy dữ liệu cũ; lượt 08:15 ngày 22/06 thấy đã đến hạn. Từ notification BT-22 có lệnh PM-22:

- Đặt trước và xuất 2 phụ tùng, giá 150.000 đồng/chiếc; sau thực hiện trả 1 chiếc.
- Công nội bộ 1,5 giờ, đơn giá 200.000 đồng/giờ, gồm 30 phút chuẩn bị ngoài khoảng dừng máy.
- Khoảng dừng đã duyệt là 12:00–13:00 ngày 22/06.
- Dịch vụ 250.000 đồng được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ.
- Nếu chi phí dịch vụ đã ghi ở nghiệm thu thì hóa đơn khớp không tăng chi phí lần nữa.
- Quyết toán toàn bộ chi phí được chấp nhận về CC-01.

### 9.2. Yêu cầu người học

1. Lập chuỗi liên kết BT-22 → PM-22 → từng chứng từ vật tư, xác nhận và mua dịch vụ.
2. Giải thích khác biệt giữa kết quả hai lượt kiểm tra điều kiện đến hạn.
3. Chỉ ra bằng chứng reservation, xuất 2 và trả 1. Tính tiêu dùng và chi phí vật tư ròng.
4. Xác nhận tổng công, thời gian dừng máy và chi phí công mà không tự tạo thêm dữ kiện giờ chuẩn bị.
5. Ghi nhận nhánh mua dịch vụ được môi trường hỗ trợ; truy PR, PO, nghiệm thu và hóa đơn về đúng lệnh.
6. Chụp hoặc xuất bằng chứng trạng thái tại mốc TECO và tại thời điểm nghiệm thu sau đó.
7. Đối chiếu actual cost trước quyết toán, số chuyển sang CC-01 và số dư lệnh sau quyết toán.
8. Nêu điều kiện còn thiếu trước khi có thể đóng nghiệp vụ.

Không cần đưa toàn bộ dữ liệu cá nhân của người thực hiện hoặc nhà cung cấp vào gói bằng chứng. Chỉ giữ thông tin cần để đối chiếu bài tập.

### 9.3. Biểu mẫu đối chiếu

| Nhóm | Số chứng từ thực trên bản sao | Dòng/công đoạn | Đối tượng nhận | Lượng/giá trị | Ngày nghiệp vụ và thời điểm nhập | Kết quả |
|---|---|---|---|---|---|---|
| Notification và lệnh | Điền số ánh xạ BT-22, PM-22 | Tham chiếu hai chiều | EQ-01 / FL-01 | Không áp dụng | Theo hồ sơ | Đúng/sai |
| Dự trữ phụ tùng | Điền số reservation | Dòng vật tư | PM-22 | 2 chiếc | Theo ngày cần | Đúng/sai |
| Xuất phụ tùng | Điền số chứng từ | Dòng xuất | PM-22 | 2 chiếc | Theo chứng từ | Đúng/sai |
| Trả phụ tùng | Điền số chứng từ | Dòng trả và tham chiếu xuất | PM-22 | 1 chiếc | Theo chứng từ | Đúng/sai |
| Xác nhận công | Điền số xác nhận | Công đoạn tương ứng | PM-22 | Tổng 1,5 giờ | Tách thực hiện và nhập | Đúng/sai |
| Mua và nghiệm thu | Điền PR, PO, nghiệm thu | Dòng dịch vụ | PM-22 | 250.000 đồng | Nghiệm thu sau TECO | Đúng/sai |
| Hóa đơn | Điền số hóa đơn | Tham chiếu PO/nghiệm thu | Theo chuỗi mua | Khớp dịch vụ | Theo chứng từ | Đúng/sai |
| Quyết toán | Điền số chứng từ | Kỳ quyết toán | CC-01 | Tự tính | Theo kỳ thử | Đúng/sai |

## 10. Tự đối chiếu kết quả

Chỉ xem phần này sau khi hoàn thành bảng bằng chứng.

### 10.1. Dòng thời gian

- Số đo 2.001 phản ánh tình trạng đo lúc 16:00 ngày 21/06.
- Dữ liệu mới đến hệ thống lúc 08:00 ngày 22/06.
- Lượt kiểm tra cuối 21/06 chưa thấy dữ liệu mới nên không thể dựa vào nó để kết luận đã đến hạn.
- Lượt 08:15 ngày 22/06 thấy số đo 2.001 và xác định đã vượt mốc 2.000.
- Khoảng dừng 12:00–13:00 vẫn là một giờ; công 1,5 giờ gồm phần chuẩn bị ngoài khoảng này.

### 10.2. Số lượng và chi phí đúng

```text
Vật tư:
  Xuất 2 × 150.000                       = 300.000 đồng
  Trả 1 × 150.000                        = 150.000 đồng giảm chi phí
  Tiêu dùng ròng 2 - 1                   = 1 chiếc
  Chi phí vật tư ròng                    = 150.000 đồng

Công nội bộ:
  1,5 giờ × 200.000 đồng/giờ              = 300.000 đồng

Dịch vụ mua ngoài:
  Chi phí được chấp nhận                 = 250.000 đồng

Tổng chi phí PM-22 trước quyết toán:
  150.000 + 300.000 + 250.000             = 700.000 đồng

Quyết toán toàn bộ về CC-01:
  Chi phí được chuyển                    = 700.000 đồng
  Số dư PM-22 sau quyết toán              = 0 đồng
```

Giả định bài tập không có thuế, phụ phí, chênh lệch hóa đơn hoặc khoản khác. Nếu báo cáo cho thấy tổng khác 700.000, phải tìm dòng chứng từ giải thích, không điều chỉnh bằng một bút toán tổng hợp không có căn cứ.

### 10.3. Các con số báo động

| Kết quả quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Vật tư 300.000 | Có thể thiếu phiếu trả hoặc phiếu trả vào sai lệnh |
| Công 200.000 | Có thể chỉ ghi một giờ dừng máy, bỏ 30 phút chuẩn bị |
| Công 600.000 | Có thể ghi cả xác nhận thành phần lẫn xác nhận tổng |
| Dịch vụ 500.000 | Có thể đếm hai lần nghiệm thu và hóa đơn hoặc có chứng từ dịch vụ trùng |
| Tổng 450.000 sau TECO | Có thể chưa nhận chi phí dịch vụ 250.000 theo thứ tự của đề |
| Tổng 850.000 | Có thể chưa giảm chi phí vật tư trả lại |
| CC-01 chưa nhận đủ 700.000 | Kiểm tra quy tắc, kỳ, lỗi chạy hoặc quyết toán mới một phần |

Những con số này là gợi ý khoanh vùng theo dữ liệu bài, không đủ để kết luận nguyên nhân. Luôn truy về dòng chứng từ.

## 11. Thử sai có kiểm soát trên bản sao

Mỗi phép thử độc lập phải khôi phục trạng thái hoặc đảo đúng chứng từ thử trước khi chạy nhánh khác.

| Phép thử | Kết quả cần kiểm tra | Cách xử lý |
|---|---|---|
| Chỉ có reservation 2 chiếc, chưa xuất | Chưa có tiêu dùng vật tư thực tế từ reservation | Không đưa 300.000 vào actual cost chỉ vì đã dự trữ |
| Bỏ phiếu trả 1 chiếc | Vật tư đang cao hơn đúng 150.000 | Ghi nhận phiếu trả thực, truy lại PM-22 |
| Xác nhận 1 giờ thay vì 1,5 giờ | Công thiếu 100.000 | Sửa bằng quy trình hủy/đảo và xác nhận đúng, giữ lịch sử |
| Gán dịch vụ sang lệnh khác | Chuỗi PO/nghiệm thu không khớp PM-22 | Xác minh và xử lý sai account assignment bằng nghiệp vụ được phép |
| Ghi lại cùng một xác nhận công | Phải phát hiện, không chấp nhận tăng công không có thực | Kiểm tra số xác nhận, tham chiếu nguồn và hủy phần trùng nếu đã ghi |
| Đưa hóa đơn khớp thành chi phí dịch vụ mới | Tổng dịch vụ sai thành 500.000 | Kiểm tra cách ghi nhận và đảo phần sai, không sửa số tiền báo cáo |
| Đóng nghiệp vụ trước khi nhận dịch vụ | Chưa đáp ứng hồ sơ và số tiền của đề | Giữ trạng thái chờ, hoàn tất chuỗi dịch vụ và đối chiếu trước |
| Chuyển 700.000 vào MO-06 | Sai đối tượng nhận đã duyệt | Chặn hoặc xử lý sai quyết toán theo quyền, đối chiếu lại CC-01 |

Không mặc định SAP tự chống trùng mọi nguồn nhập. Với dữ liệu tích hợp hoặc tệp nhập, kiểm tra khóa tham chiếu nguồn, số xác nhận và chứng từ đã tồn tại trước khi xử lý lại.

## 12. Tiêu chí hoàn thành bài

Gói bằng chứng đạt khi đáp ứng đồng thời:

- BT-22 và PM-22 liên kết đúng EQ-01/FL-01, truy được hai chiều.
- Thời điểm đo, nhập bù và kiểm tra điều kiện được phân biệt.
- Dự trữ 2, xuất 2, trả 1; tiêu dùng ròng 1 chiếc và chi phí vật tư 150.000.
- Tổng công 1,5 giờ được ghi một lần về mặt chi phí, trị giá 300.000; không biến thành 1,5 giờ dừng máy.
- Nhánh mua dịch vụ được nêu rõ, tham chiếu xuyên suốt và chi phí dịch vụ chỉ 250.000.
- Nghiệm thu sau hoàn tất kỹ thuật được chứng minh theo đúng thứ tự tình huống; hạn chế trạng thái nếu có được báo rõ.
- PM-22 có 700.000 chi phí được chấp nhận, quyết toán đủ về CC-01 và số dư bằng 0.
- Không cộng các chi phí này vào MO-06; không đóng nghiệp vụ khi còn hồ sơ tài chính chưa xử lý.

Điểm cốt lõi là chứng minh **sự kiện thực tế, chứng từ và đối tượng chi phí khớp nhau**. Một trạng thái hoàn tất hoặc một tổng chi phí đúng chưa đủ nếu không giải thích được các dòng đã tạo nên kết quả đó.

