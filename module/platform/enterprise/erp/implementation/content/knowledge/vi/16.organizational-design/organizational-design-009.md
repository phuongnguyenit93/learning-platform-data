# Kiểm soát thay đổi cấu trúc ảnh hưởng dữ liệu đã phát sinh

## 1. Vì sao thay đổi cơ cấu tổ chức là thay đổi ERP có rủi ro dữ liệu?

Trong **ERP_IMPLEMENTATION**, cấu trúc tổ chức không chỉ là sơ đồ phòng ban để hiển thị trên màn hình. Nó thường là nền tảng để xác định pháp nhân sở hữu giao dịch, đơn vị chịu ngân sách, trung tâm chi phí, kho/nhà máy, tổ chức mua hàng, tổ chức bán hàng, profit center, người phê duyệt, quyền truy cập và chiều báo cáo. Một thay đổi như gộp hai phòng ban, tách một trung tâm chi phí, chuyển nhân viên sang đơn vị mới hoặc đóng một kho có thể tác động đến dữ liệu chủ, giao dịch đang mở, quy tắc hạch toán và báo cáo lịch sử.

Nếu người quản trị chỉ đổi tên hoặc thay mã tổ chức trực tiếp trong ERP, các giao dịch đã phát sinh có thể bị diễn giải sai. Báo cáo chi phí kỳ trước có thể chuyển sang đơn vị mới dù thời điểm đó đơn vị mới chưa tồn tại; PO đang mở có thể mất người chịu trách nhiệm; tài sản cố định có thể bị chuyển cost center hồi tố; quyền duyệt có thể cấp cho nhầm nhóm; giao diện tích hợp có thể tiếp tục gửi mã tổ chức cũ sau ngày hiệu lực.

Vì vậy, **kiểm soát thay đổi cấu trúc tổ chức** là một quy trình quản trị thay đổi có ảnh hưởng đến dữ liệu và hoạt động. Nó cần xác định bản chất thay đổi, ngày hiệu lực, chủ sở hữu dữ liệu, cách xử lý lịch sử, giao dịch mở, phân quyền, tích hợp, báo cáo và bằng chứng đối soát. Mục tiêu là để dữ liệu phản ánh đúng cơ cấu tại thời điểm nghiệp vụ xảy ra, đồng thời các giao dịch sau ngày chuyển đổi đi theo cấu trúc mới.

Sau bài học, người học có thể:

- Phân biệt thay đổi tên/mã đơn vị, tái cơ cấu nội bộ và thay đổi pháp nhân.
- Nhận diện những đối tượng ERP bị ảnh hưởng bởi việc gộp, tách, đóng hoặc chuyển đơn vị.
- Thiết kế ngày hiệu lực và mapping tổ chức cũ–mới mà vẫn bảo toàn lịch sử.
- Xác định cách xử lý giao dịch đã ghi sổ, giao dịch đang mở và số dư chuyển tiếp.
- Đánh giá tác động đến workflow, quyền truy cập, dữ liệu chủ, tích hợp và báo cáo.
- Lập quy trình phê duyệt, cutover, kiểm thử và đối soát cho thay đổi cơ cấu.
- Xây dựng tiêu chí go/no-go và kế hoạch khôi phục khi thay đổi gây sai lệch.

Bài tập trung vào thay đổi cơ cấu nội bộ như phòng ban, đơn vị kinh doanh và cost center. Các trường hợp sáp nhập, chia tách pháp nhân, chuyển quyền sở hữu hoặc thay đổi đăng ký pháp lý cần thêm đánh giá pháp lý, thuế và kế toán chuyên biệt theo từng địa phương; không thể xử lý như một thao tác đổi mã phòng ban.

## 2. Phân biệt các loại thay đổi tổ chức

Trước khi cập nhật ERP, cần phân loại thay đổi. Cùng một thao tác nhìn thấy trên màn hình có thể mang ý nghĩa và hệ quả rất khác nhau.

| Loại thay đổi | Ví dụ | Ảnh hưởng điển hình |
| --- | --- | --- |
| **Đổi tên hiển thị** | “Phòng Kinh doanh miền Bắc” đổi thành “Phòng Kinh doanh phía Bắc” | Tên hiển thị và tài liệu; mã định danh có thể giữ nguyên |
| **Đổi mã tổ chức** | CC-110 đổi thành CC-210 theo chuẩn mã mới | Mapping, tham chiếu giao dịch, báo cáo và tích hợp |
| **Chuyển người/nhóm** | Nhân viên chuyển từ bộ phận A sang B | Quản lý trực tiếp, quyền, workflow, phân bổ nhân sự |
| **Gộp đơn vị** | Hai phòng ban cùng chức năng gộp thành một | Owner, ngân sách, cost center, giao dịch mở và báo cáo |
| **Tách đơn vị** | Một đơn vị bán hàng tách thành hai vùng | Quy tắc phân bổ giao dịch, khách hàng, nhân viên, hạn mức |
| **Đóng đơn vị** | Ngừng hoạt động một kho hoặc cost center | Chặn giao dịch mới, xử lý số dư và chứng từ còn mở |
| **Thành lập đơn vị mới** | Tạo nhà máy, kho hoặc business unit | Dữ liệu chủ, quyền, workflow, tài khoản, tích hợp |
| **Thay đổi quan hệ tổ chức** | Một phòng ban chuyển từ khối Vận hành sang khối Thương mại | Cây báo cáo, phê duyệt, phân quyền và phân tích |
| **Thay đổi pháp nhân** | Chuyển hoạt động từ công ty A sang công ty B | Quyền sở hữu, hợp đồng, thuế, hóa đơn, sổ sách và giao dịch liên công ty |

### 2.1. Đổi tên không giống đổi mã

Nếu chỉ đổi tên hiển thị và mã tổ chức vẫn giữ nguyên, các tham chiếu kỹ thuật có thể không cần thay đổi. Tuy nhiên, phải cập nhật biểu mẫu, báo cáo, hướng dẫn, danh bạ và nội dung workflow có hiển thị tên cũ.

Nếu đổi mã, cần xác định mã cũ có được giữ làm alias hay không, hệ thống nào nhận mã mới, giao dịch lịch sử hiển thị mã nào và báo cáo có cần quy đổi hay không. **Không tái sử dụng mã cũ cho một đơn vị mới** nếu việc đó làm người dùng hiểu nhầm lịch sử.

### 2.2. Thay đổi nội bộ không tự động làm đổi pháp nhân

Gộp hai phòng ban trong cùng một pháp nhân thường là thay đổi quản trị nội bộ. Nó không mặc nhiên làm thay đổi chủ thể trên hợp đồng, hóa đơn hoặc sổ kế toán.

Ngược lại, chuyển một hoạt động từ pháp nhân A sang pháp nhân B có thể ảnh hưởng quyền sở hữu hàng, tài sản, hợp đồng, công nợ, thuế, hóa đơn và báo cáo pháp định. Phải có phương án chuyển giao được các chủ sở hữu nghiệp vụ và chuyên gia có thẩm quyền phê duyệt. Không dùng một thao tác đổi company code hoặc đổi tên đơn vị để thay thế quy trình chuyển giao pháp nhân.

## 3. Những lớp cấu trúc tổ chức thường có trong ERP

Một ERP có thể biểu diễn tổ chức ở nhiều chiều. Tên đối tượng khác nhau giữa sản phẩm, phiên bản và cấu hình; điều quan trọng là hiểu ý nghĩa nghiệp vụ.

| Lớp cấu trúc | Ví dụ | Quy trình/dữ liệu có thể phụ thuộc |
| --- | --- | --- |
| **Legal entity / Company** | Công ty TM01, TM02 | Hợp đồng, hóa đơn, sổ cái, thuế, AR/AP |
| **Business unit / Division** | Khối Thương mại, Khối Sản xuất | Báo cáo quản trị, phân bổ ngân sách, phê duyệt |
| **Department / Organization unit** | Phòng Mua hàng, Phòng Kế toán | Nhân sự, workflow, trách nhiệm |
| **Cost center** | CC-110, CC-120 | Chi phí, ngân sách, phân bổ |
| **Profit center** | PC-01, PC-02 | Kết quả kinh doanh theo đơn vị |
| **Plant / Factory** | Nhà máy F01 | Sản xuất, kế hoạch, định mức, hàng tồn |
| **Warehouse / Location** | Kho K01, vị trí A01 | Nhập/xuất, tồn kho, kiểm kê |
| **Purchasing organization/group** | M01, nhóm mua GP-01 | Quyền mua, nhà cung cấp, hợp đồng |
| **Sales organization/channel** | SO-01, kênh bán online | Đơn hàng, giá, doanh thu và báo cáo |
| **Reporting hierarchy** | Cây báo cáo tập đoàn | Hợp nhất, KPI và quản trị |
| **Approval hierarchy** | Trưởng bộ phận → giám đốc khối | Workflow và giới hạn thẩm quyền |
| **Security scope** | Pháp nhân/kho/đơn vị được truy cập | Quyền xem, tạo, sửa, duyệt và ghi sổ |

Một phòng ban có thể dùng chung cost center hoặc một phòng ban có thể phân bổ chi phí vào nhiều cost center. Quan hệ không nhất thiết là một-một. Thiết kế thay đổi cần kiểm tra **quan hệ thực tế**, không giả định mọi đối tượng tổ chức đều có cùng cấu trúc cây.

## 4. Nguyên tắc bảo toàn dữ liệu lịch sử

### 4.1. Không sửa ngược lịch sử chỉ để phản ánh cơ cấu hiện tại

Giao dịch được ghi nhận tại một thời điểm thường phải giữ nguyên thông tin tổ chức có hiệu lực khi giao dịch xảy ra, trừ khi có quyết định điều chỉnh hợp lệ. Ví dụ, chi phí phát sinh tháng 3 thuộc CC-110; từ tháng 7 CC-110 được gộp vào CC-130. Báo cáo tháng 3 vẫn phải có khả năng thể hiện CC-110 như cấu trúc lúc đó, đồng thời báo cáo quản trị có thể cung cấp góc nhìn quy đổi sang cơ cấu mới nếu doanh nghiệp có quy tắc mapping.

Cần phân biệt:

- **Lịch sử nguyên gốc:** giao dịch và mã tổ chức được ghi tại thời điểm phát sinh.
- **Cơ cấu hiện hành:** đơn vị đang hoạt động tại ngày báo cáo.
- **Mapping quản trị:** quy tắc gom/tách số liệu lịch sử theo cây tổ chức mới để so sánh.
- **Điều chỉnh hồi tố:** chỉ thực hiện khi có căn cứ, phê duyệt và quy trình kế toán phù hợp; không tự sửa trường để làm báo cáo nhìn nhất quán.

### 4.2. Quản lý hiệu lực theo thời gian

Với tổ chức có thay đổi, nên quản lý tối thiểu:

- Mã tổ chức ổn định hoặc mã phiên bản.
- Tên và thuộc tính.
- Đơn vị cha/quan hệ phân cấp.
- Ngày bắt đầu hiệu lực.
- Ngày kết thúc hiệu lực (nếu có).
- Trạng thái hoạt động.
- Người phê duyệt, lý do và change ID.
- Mapping sang mã cũ/mã mới và các hệ thống liên quan.

Ví dụ:

| Mã | Tên | Hiệu lực từ | Hiệu lực đến | Trạng thái |
| --- | --- | --- | --- | --- |
| CC-110 | Kinh doanh miền Bắc | 01/01/2025 | 30/06/2026 | Đã kết thúc hiệu lực |
| CC-120 | Kinh doanh miền Trung | 01/01/2025 | 30/06/2026 | Đã kết thúc hiệu lực |
| CC-130 | Kinh doanh khu vực phía Bắc và miền Trung | 01/07/2026 | Chưa xác định | Đang hoạt động |

Bảng chỉ minh họa. Nếu hai đơn vị được gộp, phải quyết định CC-130 kế thừa ngân sách, nhân sự, trách nhiệm và báo cáo từ CC-110/CC-120 như thế nào. Không mặc định cộng mọi thuộc tính hoặc chuyển mọi giao dịch mở sang CC-130.

### 4.3. Valid time và transaction time

Trong các mô hình dữ liệu cần lưu lịch sử, có thể phân biệt:

- **Valid time:** thời gian giá trị có hiệu lực trong nghiệp vụ.
- **Transaction time:** thời điểm hệ thống thực sự ghi nhận hoặc cập nhật dữ liệu.

Ví dụ quyết định tổ chức được ký ngày 20/06, có hiệu lực từ 01/07, nhưng được nhập ERP ngày 25/06. Hệ thống cần giữ cả ngày hiệu lực 01/07 và thời điểm ghi nhận 25/06. Nếu nhập muộn ngày 05/07, phải lưu thời điểm cập nhật thực tế và căn cứ cho hiệu lực đã được phê duyệt; không giả vờ rằng hệ thống đã biết thay đổi từ 01/07.

## 5. Xác định phạm vi ảnh hưởng trước khi thay đổi

Một thay đổi cơ cấu cần có **impact assessment** trước khi sửa dữ liệu. Không chỉ kiểm tra bảng tổ chức; phải truy vết mọi đối tượng tham chiếu mã đơn vị bị thay đổi.

| Nhóm ảnh hưởng | Câu hỏi cần kiểm tra | Ví dụ dữ liệu |
| --- | --- | --- |
| Dữ liệu tổ chức | Đơn vị nào được tạo/gộp/tách/đóng? | Department, cost center, profit center |
| Nhân sự | Ai chuyển đơn vị, quản lý mới là ai? | Employee, manager, position, approval delegate |
| Quyền | Ai được xem, tạo, sửa, duyệt dữ liệu nào? | Role, security group, legal entity/warehouse scope |
| Quy trình | Workflow nào dùng cây tổ chức hoặc người duyệt? | PR, PO, invoice, expense, leave |
| Giao dịch mở | Chứng từ chưa hoàn tất đang gắn đơn vị nào? | PR/PO/SO, phiếu kho, hóa đơn, yêu cầu chi |
| Số dư và ngân sách | Số dư, ngân sách và cam kết thuộc đơn vị nào? | Cost center balance, budget, commitment |
| Tài sản | Tài sản nào thuộc bộ phận/vị trí bị thay đổi? | Asset owner, custodian, location, depreciation allocation |
| Kho/sản xuất | Mã kho, plant, tuyến cung ứng có thay đổi? | Stock, BOM, routing, production order |
| Tích hợp | Hệ thống ngoài có dùng mã cũ? | WMS, CRM, HRM, payroll, BI, bank file |
| Báo cáo | Cây tổ chức và KPI có đổi định nghĩa? | P&L, budget vs actual, headcount, inventory |
| Kiểm soát/pháp lý | Có cần thông báo, phê duyệt hoặc chứng từ pháp lý? | Delegation, tax, contract, statutory records |

### 5.1. Tìm tham chiếu theo mã, không chỉ theo tên

Khi một cost center bị đóng, cần tìm tất cả đối tượng đang tham chiếu mã đó: ngân sách, recurring journal, template phân bổ, PO còn mở, tài sản, nhân viên, tài khoản workflow, báo cáo và giao diện. Tên có thể khác giữa hệ thống, nên việc kiểm tra phải dựa trên **ID, mapping và quan hệ dữ liệu**.

Nếu ERP hỗ trợ dependency report hoặc where-used analysis, dùng nó để tìm tham chiếu. Nếu không, cần truy vấn/đối chiếu qua báo cáo được phép, data catalog và danh sách tích hợp do nhóm dự án quản lý. Mọi kết quả cần có owner xác nhận, không tự động chuyển toàn bộ tham chiếu sang đơn vị mới.

## 6. Quy trình quản trị thay đổi cơ cấu

### 6.1. Các bước chính

1. **Đề xuất:** đơn vị bảo trợ gửi change request với lý do, phạm vi, ngày hiệu lực mong muốn và kết quả cần đạt.
2. **Phân loại:** xác định thay đổi nội bộ hay pháp nhân; gộp, tách, đổi tên, đổi mã, đóng hoặc thành lập mới.
3. **Đánh giá tác động:** xác định dữ liệu, giao dịch mở, ngân sách, quyền, workflow, tích hợp, báo cáo và pháp lý liên quan.
4. **Thiết kế phương án:** tạo mã mới/giữ mã, mapping cũ-mới, ngày hiệu lực, cách xử lý lịch sử và giao dịch đang mở.
5. **Phê duyệt:** chủ đơn vị, Finance, HR, Operations, IT/Security và cấp có thẩm quyền duyệt theo phạm vi.
6. **Chuẩn bị:** cập nhật master data, role, workflow, mapping, báo cáo và kế hoạch truyền thông.
7. **Kiểm thử:** kiểm tra môi trường thử, các giao dịch mới, giao dịch mở, quyền và báo cáo lịch sử.
8. **Cutover:** freeze thay đổi liên quan, thực hiện theo runbook và xác nhận từng checkpoint.
9. **Đối soát:** so sánh dữ liệu trước/sau, số dư, giao dịch, quyền và báo cáo.
10. **Đóng thay đổi:** ký nghiệm thu, cập nhật tài liệu và theo dõi sau hiệu lực.

### 6.2. Sơ đồ quy trình

```mermaid
flowchart TD
    A["Đề xuất thay đổi cơ cấu"] --> B["Phân loại: nội bộ hay pháp nhân"]
    B --> C["Impact assessment: dữ liệu, giao dịch, quyền, báo cáo, tích hợp"]
    C --> D["Thiết kế mapping và ngày hiệu lực"]
    D --> E{"Được phê duyệt?"}
    E -->|Không| F["Trả lại / hủy có lý do"]
    F --> A
    E -->|Có| G["Chuẩn bị master, workflow, role và giao diện"]
    G --> H["SIT/UAT và đối soát thử"]
    H --> I{"Điều kiện cutover đạt?"}
    I -->|Không| J["Khắc phục hoặc dời ngày hiệu lực"]
    J --> H
    I -->|Có| K["Cutover theo runbook"]
    K --> L["Đối soát sau thay đổi"]
    L --> M["Ký nghiệm thu và theo dõi"]
```

## 7. Thiết kế mapping khi gộp, tách hoặc đổi mã đơn vị

### 7.1. Gộp hai cost center

Ví dụ CC-110 và CC-120 được gộp vào CC-130 từ ngày 01/07/2026.

| Mã cũ | Mã mới | Ngày hiệu lực mapping | Phạm vi áp dụng | Quy tắc |
| --- | --- | --- | --- | --- |
| CC-110 | CC-130 | 01/07/2026 | Giao dịch mới từ ngày hiệu lực | Giao dịch trước 01/07 giữ mã CC-110 |
| CC-120 | CC-130 | 01/07/2026 | Giao dịch mới từ ngày hiệu lực | Giao dịch trước 01/07 giữ mã CC-120 |

Mapping này không đồng nghĩa mọi số dư lịch sử tự động được đổi mã. Báo cáo quản trị có thể tổng hợp CC-110 và CC-120 vào CC-130 theo một **view quy đổi**, nhưng sổ gốc vẫn giữ tham chiếu ban đầu nếu không có điều chỉnh được duyệt.

Cần quyết định riêng:

- Ngân sách còn lại của CC-110 và CC-120 có cộng vào CC-130 không?
- PO đã cam kết trước ngày 01/07 tiếp tục thuộc mã cũ hay chuyển trách nhiệm ngân sách?
- Nhân viên và tài sản nào được chuyển, ngày hiệu lực nào?
- Workflow đang chờ duyệt có dùng người duyệt cũ hay mới?
- Báo cáo so sánh kỳ trước có cần trình bày theo cơ cấu cũ, cơ cấu mới hoặc cả hai?

### 7.2. Tách một đơn vị thành hai

Ví dụ CC-200 tách thành CC-210 và CC-220 từ ngày 01/07. Không thể ánh xạ một mã cũ sang hai mã mới chỉ bằng một dòng mapping; cần quy tắc phân chia theo thuộc tính hoặc đối tượng.

| Đối tượng cũ | Quy tắc phân bổ | Đích |
| --- | --- | --- |
| Nhân viên thuộc nhóm bán lẻ | Theo danh sách nhân sự được HR phê duyệt | CC-210 |
| Nhân viên thuộc nhóm bán buôn | Theo danh sách nhân sự được HR phê duyệt | CC-220 |
| PO mở cho hàng bán lẻ | Theo dòng hàng/đơn vị yêu cầu | CC-210 |
| PO mở cho hàng bán buôn | Theo dòng hàng/đơn vị yêu cầu | CC-220 |
| Chi phí chung chưa phân bổ | Theo driver phân bổ được Finance phê duyệt | CC-210/CC-220 theo tỷ lệ |
| Tài sản dùng chung | Theo vị trí/người quản lý/chính sách phân bổ | CC-210/CC-220 hoặc đơn vị quản lý riêng |

Không tự chia đều số dư chỉ vì có hai đơn vị mới. Nếu thiếu dữ liệu xác định, phải có quyết định của chủ nghiệp vụ và Finance về cách xử lý; ghi rõ phần chưa phân bổ và người chịu trách nhiệm.

### 7.3. Đổi mã nhưng giữ nguyên bản chất đơn vị

Nếu chỉ thay mã để chuẩn hóa, có thể giữ một định danh nội bộ ổn định và thay mã hiển thị bên ngoài. Nếu sản phẩm ERP dùng mã làm khóa chính, cần đánh giá kỹ việc đổi mã: có thể phải đóng mã cũ, tạo mã mới và liên kết alias thay vì sửa trực tiếp. Cần kiểm tra mọi giao diện, báo cáo và tài liệu sử dụng mã.

## 8. Xử lý giao dịch đã phát sinh và giao dịch đang mở

### 8.1. Phân biệt giao dịch đã ghi sổ và giao dịch đang xử lý

| Trạng thái | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Đã hoàn tất/đã ghi sổ | Hóa đơn đã ghi AP, bút toán chi phí tháng trước | Giữ nguyên lịch sử; điều chỉnh chỉ khi có căn cứ và phê duyệt |
| Đang mở/chưa hoàn tất | PR/PO đang chờ, yêu cầu chi chưa duyệt | Quyết định chuyển owner, cost center hoặc tiếp tục theo mã cũ |
| Đã phát sinh nhưng chưa đồng bộ | Phiếu nhận ở WMS chưa về ERP | Đối soát sự kiện và xác định ngày nghiệp vụ trước khi cutover |
| Giao dịch định kỳ tương lai | Recurring journal, kế hoạch ngân sách, lịch phân bổ | Cập nhật quy tắc cho kỳ hiệu lực tương lai |
| Giao dịch có nhiều kỳ | Hợp đồng, dự án, tài sản khấu hao nhiều năm | Xác định cách phân bổ/ghi nhận tiếp theo và giữ lịch sử |

**Không sửa hàng loạt mã trên chứng từ đã ghi sổ** chỉ để làm cho tất cả giao dịch mang mã tổ chức hiện tại. Nếu cần báo cáo theo cơ cấu mới, tạo mapping báo cáo có phiên bản. Nếu có điều chỉnh kế toán thực sự, ghi nhận theo quy trình và kỳ được phép, giữ tham chiếu tới chứng từ gốc.

### 8.2. Quy tắc cho chứng từ đang mở

Với mỗi loại chứng từ, xác định:

- Có thể tiếp tục theo mã cũ đến khi hoàn tất hay phải chuyển sang mã mới?
- Ai là owner sau ngày hiệu lực?
- Người phê duyệt có còn quyền và thẩm quyền không?
- Ngân sách/commitment thuộc đơn vị cũ hay đơn vị mới?
- Hệ thống nào cập nhật mã và ngày hiệu lực?
- Chứng từ liên kết có cần cập nhật cùng lúc không?
- Có cần thông báo đối tác hoặc bộ phận khác?

Ví dụ PO được phát hành ngày 20/06 bởi CC-110, còn nhận 40% hàng vào tháng 7. Có thể giữ mã CC-110 trên chứng từ gốc nhưng chuyển **owner xử lý** và ngân sách tương lai sang CC-130 từ 01/07 nếu chính sách cho phép. Hoặc có thể thực hiện thay đổi phân bổ bằng một giao dịch điều chỉnh được duyệt. Không nên âm thầm thay cost center trên PO và các hóa đơn đã ghi nhận trước đó.

### 8.3. Bảo toàn liên kết và audit trail

Khi chuyển một giao dịch đang mở, cần giữ:

- Mã chứng từ gốc và ID nội bộ.
- Mã đơn vị trước/sau và ngày hiệu lực.
- Owner cũ/mới và người phê duyệt.
- Số lượng/giá trị đã thực hiện và còn lại.
- Trạng thái trước/sau cutover.
- Các giao dịch liên quan (GR, invoice, payment, asset).
- Lý do và change ID.

Điều này giúp người kiểm tra hiểu vì sao một PO có mã đơn vị cũ nhưng người xử lý hiện tại thuộc đơn vị mới.

## 9. Tác động đến tài chính, ngân sách và báo cáo

### 9.1. Cost center và profit center

Thay đổi cost center có thể ảnh hưởng tới phân bổ chi phí, ngân sách, chi phí nhân sự, chi phí tài sản và các bút toán tương lai. Thay đổi profit center có thể ảnh hưởng cách trình bày kết quả kinh doanh. Hai chiều này không nhất thiết giống nhau.

Finance cần xác định:

- Số dư ngân sách còn lại có chuyển không?
- Cam kết mua chưa nhận có chuyển owner/commitment không?
- Chi phí định kỳ từ tháng hiệu lực sẽ hạch toán vào đâu?
- Các khoản trả trước, dồn tích và phân bổ nhiều kỳ xử lý thế nào?
- Báo cáo quản trị có cần restate kỳ so sánh không?
- Sổ cái và báo cáo pháp định có phải giữ nguyên mã tại thời điểm phát sinh?

### 9.2. Ví dụ phân bổ chi phí trước và sau ngày hiệu lực

Giả sử chi phí dịch vụ tháng 6 là 12.000.000 đồng, phát sinh khi CC-110 và CC-120 vẫn hoạt động. Từ tháng 7 hai đơn vị gộp thành CC-130.

| Kỳ | Cách ghi nhận | Kết quả |
| --- | --- | --- |
| Tháng 6 | Ghi theo chứng từ và phân bổ đã được duyệt vào CC-110/CC-120 | Giữ lịch sử tháng 6 |
| Tháng 7 trở đi | Giao dịch mới theo CC-130 | Dùng cơ cấu mới |
| Báo cáo so sánh quản trị | Có thể trình bày thêm view quy đổi CC-110 + CC-120 → CC-130 | Phải ghi rõ đây là mapping phân tích |

Nếu cần trình bày lại kỳ so sánh theo cơ cấu mới, phải giữ cả **số liệu nguyên gốc** và **bản trình bày quy đổi**, cùng phiên bản mapping và cách tính. Không ghi đè số liệu kế toán gốc chỉ để báo cáo quản trị có một cây tổ chức đồng nhất.

### 9.3. Ngân sách và commitment

Gộp cost center không có nghĩa tự động cộng ngân sách và cam kết. Ví dụ CC-110 có ngân sách còn 30 triệu và commitment PO 20 triệu; CC-120 có ngân sách còn 50 triệu và commitment 15 triệu. Nếu gộp vào CC-130, cần xác nhận:

- Ngân sách được chuyển là 80 triệu hay phải điều chỉnh theo quyết định mới?
- Commitment 35 triệu được giữ theo từng PO hay chuyển owner?
- Có khoản đã chi nhưng chưa hạch toán cần ghi nhận?
- Có hạn mức phê duyệt mới cho CC-130 không?
- Báo cáo budget vs actual phải phân biệt ngân sách gốc và ngân sách sau tái cơ cấu?

Số liệu ví dụ chỉ minh họa; quyết định ngân sách thuộc chủ ngân sách và Finance.

## 10. Tác động đến nhân sự, workflow và phân quyền

### 10.1. Nhân sự và người quản lý

Thay đổi phòng ban thường kéo theo thay đổi manager, chức danh, nhóm phê duyệt, trung tâm chi phí và quyền xem dữ liệu. HR cần xác nhận danh sách nhân viên, ngày hiệu lực và cơ cấu quản lý; IAM/ERP cần cập nhật role và phạm vi dữ liệu.

Không chỉ chuyển nhân viên sang đơn vị mới trong master data. Cần xem xét:

- Chứng từ đang chờ người đó duyệt.
- Ủy quyền tạm thời và thời hạn.
- Quyền truy cập kho, pháp nhân hoặc báo cáo cũ.
- Quyền đại diện đơn vị trên workflow.
- Trách nhiệm bàn giao hồ sơ, công việc và tài sản.
- Các tài khoản dịch vụ hoặc nhóm quyền gắn với đơn vị.

### 10.2. Workflow có tham chiếu cây tổ chức

Ví dụ PR được gửi tới “manager của người yêu cầu”. Nếu người yêu cầu chuyển từ CC-110 sang CC-130, workflow mới phải tìm manager theo ngày hiệu lực và chính sách. Nhưng PR được tạo trước 01/07 và đang chờ duyệt có thể cần tiếp tục theo người duyệt cũ hoặc chuyển sang người mới theo quyết định.

Cần kiểm thử hai loại giao dịch:

- **Giao dịch mới sau ngày hiệu lực:** đi theo cơ cấu và quyền mới.
- **Giao dịch đang mở trước ngày hiệu lực:** theo quy tắc chuyển tiếp được duyệt; không tự thay người duyệt nếu chưa xác định.

### 10.3. Phân quyền theo nguyên tắc tối thiểu

Sau khi gộp đơn vị, có thể cần mở rộng quyền xem cho người quản lý mới; khi tách đơn vị, có thể phải thu hẹp quyền để nhân viên chỉ xem dữ liệu thuộc phạm vi được phép. Kiểm tra cả quyền đọc và quyền ghi, bao gồm báo cáo, file export, dashboard và API.

Không để quyền cũ tồn tại vô thời hạn chỉ vì người dùng từng thuộc đơn vị cũ. Ngược lại, không thu hồi quyền trước khi hoàn tất bàn giao chứng từ nếu người đó còn trách nhiệm xử lý. Quy tắc chuyển quyền phải có ngày hiệu lực và owner.

## 11. Tác động đến dữ liệu chủ, tích hợp và hệ thống vệ tinh

Một mã tổ chức có thể được sử dụng trong nhiều hệ thống ngoài ERP:

| Hệ thống | Mối liên hệ | Việc cần kiểm tra |
| --- | --- | --- |
| HRM | Phòng ban, manager, cost center nhân viên | Đồng bộ cơ cấu và ngày hiệu lực |
| IAM/Directory | Nhóm quyền và phạm vi truy cập | Thay đổi group, thu hồi/cấp quyền |
| CRM | Sales team, territory, owner khách hàng | Chuyển owner và quyền xem tài khoản |
| WMS | Kho, site, người quản lý, nhóm tác nghiệp | Địa điểm và quyền nhập/xuất |
| Procurement portal | Tổ chức mua, người liên hệ, phê duyệt | Đơn mua và nhà cung cấp nhận đúng đầu mối |
| Payroll | Đơn vị trả lương, phân bổ chi phí nhân sự | Mapping pháp nhân/cost center |
| BI/Data warehouse | Cây tổ chức, chiều phân tích và lịch sử | Version hierarchy và báo cáo theo thời điểm |
| Ngân hàng/chi trả | Đơn vị thanh toán và tài khoản pháp nhân | Chỉ thay đổi khi có quyết định pháp lý/tài chính |
| Hóa đơn điện tử | Thông tin pháp nhân và đơn vị phát hành | Không đổi pháp nhân phát hành chỉ vì tái cơ cấu nội bộ |

### 11.1. Chuyển đổi mã tổ chức qua giao diện

Mỗi giao diện cần có mapping, ngày hiệu lực và cơ chế từ chối mã hết hiệu lực. Ví dụ WMS gửi cost center CC-110 sau ngày 01/07; ERP cần xác định giao dịch đó là:

- Giao dịch thực sự phát sinh trước ngày hiệu lực nhưng đồng bộ trễ.
- Giao dịch mới nhưng hệ thống nguồn chưa được cập nhật.
- Giao dịch thuộc chứng từ cũ vẫn được phép giữ mã cũ.
- Dữ liệu sai cần chuyển xử lý.

Không tự động đổi CC-110 thành CC-130 cho mọi thông điệp vì có thể làm sai lịch sử. Cần xét **ngày nghiệp vụ, loại giao dịch và chính sách chuyển tiếp**.

### 11.2. Chống trùng và quản lý thứ tự sự kiện

Khi cơ cấu thay đổi, các hệ thống có thể gửi đồng thời sự kiện “đơn vị cũ đóng” và “đơn vị mới hoạt động”. Cần bảo đảm consumer nhận đúng thứ tự hoặc có cơ chế xử lý version. Nếu sự kiện tạo CC-130 đến sau một giao dịch đã tham chiếu CC-130, hệ thống phải giữ trạng thái chờ hoặc báo lỗi có owner, không âm thầm bỏ thông điệp.

## 12. Tác động đến kho, nhà máy, tài sản và vận hành

### 12.1. Kho và nhà máy

Đóng hoặc gộp kho có thể ảnh hưởng:

- Tồn theo vị trí/lô/serial.
- Phiếu nhập/xuất đang mở và hàng đang đi đường.
- Đơn sản xuất, lệnh chuyển kho, kế hoạch nhận hàng.
- Mã kho trên WMS, vận tải và giao diện ERP.
- Quyền của nhân viên và lịch kiểm kê.
- Định giá tồn và báo cáo theo kho/plant.

Nếu một kho chuyển địa điểm vật lý nhưng vẫn cùng pháp nhân và cùng chức năng kế toán, có thể chỉ cần thay đổi location và kiểm soát di chuyển hàng. Nếu kho chuyển sang pháp nhân khác, phải đánh giá giao dịch chuyển quyền sở hữu, giá trị, thuế và chứng từ liên quan.

### 12.2. Tài sản cố định

Tài sản có thể gắn với cost center, người giữ, vị trí, plant và sổ khấu hao. Khi đổi cơ cấu:

- Cập nhật người quản lý/địa điểm theo ngày hiệu lực.
- Xác định có đổi cost center phân bổ khấu hao từ kỳ nào.
- Giữ nguyên nguyên giá và hao mòn lũy kế nếu chỉ thay đổi quản lý nội bộ và không có nghiệp vụ khác.
- Kiểm kê hoặc xác nhận bàn giao tài sản.
- Không ghi giảm/ghi tăng tài sản chỉ vì phòng ban đổi tên.

### 12.3. Dự án, hợp đồng và chi phí dở dang

Một dự án có thể tiếp tục qua thời điểm tái cơ cấu. Cần quyết định project owner mới, budget owner, mã WBS/cost object, quy tắc ghi nhận chi phí và cách bàn giao chứng từ. Hợp đồng đang thực hiện có thể vẫn thuộc pháp nhân cũ dù đơn vị quản lý thay đổi; không tự đổi chủ thể hợp đồng nếu chưa có quyết định hợp lệ.

## 13. Kế hoạch cutover cho thay đổi cơ cấu

### 13.1. Lập kế hoạch ngược

Một cutover có thể chia thành:

| Mốc | Công việc | Đầu ra |
| --- | --- | --- |
| Trước 4–6 tuần | Phân tích tác động và lập mapping | Impact assessment, danh sách đối tượng bị ảnh hưởng |
| Trước 3–4 tuần | Phê duyệt cơ cấu, quyền, ngân sách và ngày hiệu lực | Quyết định và baseline được ký |
| Trước 2–3 tuần | Cấu hình ở môi trường thử, đồng bộ HRM/IAM/WMS/BI | Kết quả SIT/UAT |
| Trước 1 tuần | Làm sạch danh sách giao dịch mở, người duyệt, ngân sách và tài sản | Reconciliation pre-cutover |
| Ngày cutover | Freeze thay đổi liên quan, áp dụng cấu trúc mới theo runbook | Log và checkpoint |
| Sau cutover | Đối soát giao dịch, quyền, workflow và báo cáo | Biên bản xác nhận |
| Sau 1–2 kỳ phù hợp | Đánh giá dữ liệu, báo cáo và tồn đọng | Báo cáo ổn định |

Thời lượng là gợi ý, phải tùy quy mô, số hệ thống và độ phức tạp. Một thay đổi tên phòng ban có thể đơn giản hơn việc tách pháp nhân hoặc chuyển nhiều kho.

### 13.2. Runbook cutover

1. Xác nhận quyết định tổ chức, ngày hiệu lực và danh sách mã cũ/mới.
2. Khóa thay đổi master data liên quan trong khoảng thời gian đã phê duyệt.
3. Trích xuất danh sách giao dịch mở, ngân sách, số dư, nhân viên, tài sản và mapping.
4. Xác nhận người chịu trách nhiệm cho từng giao dịch đang mở.
5. Cập nhật tổ chức, quan hệ cha-con và ngày hiệu lực.
6. Cập nhật role, workflow, approval hierarchy và người ủy quyền.
7. Cập nhật mapping và cấu hình giao diện cho hệ thống vệ tinh.
8. Chuyển/đóng các giao dịch mở theo quyết định; không thay đổi lịch sử đã ghi sổ.
9. Chạy kiểm tra quyền, tạo giao dịch mới và xử lý giao dịch trước ngày hiệu lực.
10. Đối soát báo cáo, số dư và log tích hợp.
11. Process owner/Finance/HR/IT xác nhận checkpoint.
12. Mở lại hoạt động, thông báo người dùng và theo dõi hypercare.

### 13.3. Điều kiện go/no-go

Chỉ triển khai khi:

- Quyết định cơ cấu và ngày hiệu lực đã được phê duyệt.
- Mapping cũ-mới và danh sách giao dịch mở có owner.
- Workflow và quyền mới đã kiểm thử.
- Hệ thống vệ tinh nhận đúng mã và trạng thái.
- Ngân sách/số dư và báo cáo có phương án đối soát.
- Không có giao dịch trọng yếu bị mất owner hoặc không thể tiếp tục.
- Có phương án khôi phục nếu thay đổi gây lỗi hệ thống hoặc quyền.

Nếu một điều kiện bắt buộc không đạt, dời ngày hiệu lực hoặc giới hạn phạm vi theo quyết định của cấp có thẩm quyền; không áp dụng cơ cấu mới một phần rồi để các hệ thống khác dùng cấu trúc cũ không có quy tắc chuyển tiếp.

## 14. Kiểm thử SIT/UAT và đối soát sau thay đổi

### 14.1. Ma trận kiểm thử tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| ORG-01 | Gộp CC-110 và CC-120 thành CC-130 từ 01/07 | Giao dịch mới sau ngày hiệu lực dùng CC-130; lịch sử trước đó giữ mã cũ |
| ORG-02 | Báo cáo tháng 6 và tháng 7 | Tháng 6 hiển thị cơ cấu cũ; tháng 7 theo cơ cấu mới |
| ORG-03 | PO tạo trước 01/07, nhận hàng sau 01/07 | Xử lý theo quy tắc giao dịch mở đã duyệt; không mất owner hoặc commitment |
| ORG-04 | Workflow PR mới sau ngày hiệu lực | Định tuyến theo manager/cấp duyệt mới |
| ORG-05 | PR đang chờ duyệt trước ngày hiệu lực | Chuyển tiếp theo quy tắc được duyệt; không tự gửi sai người |
| ORG-06 | Nhân viên chuyển đơn vị | Quyền và phạm vi dữ liệu cập nhật đúng ngày hiệu lực |
| ORG-07 | WMS gửi mã CC-110 cho giao dịch phát sinh trước ngày hiệu lực nhưng đồng bộ trễ | ERP nhận đúng theo ngày nghiệp vụ và mapping lịch sử |
| ORG-08 | WMS gửi CC-110 cho giao dịch mới sau ngày hiệu lực | Bị cảnh báo/giữ xử lý theo quy tắc, không tự đổi không kiểm soát |
| ORG-09 | Tài sản đang thuộc CC-110 | Lịch sử khấu hao trước ngày hiệu lực giữ nguyên; phân bổ tương lai theo quyết định |
| ORG-10 | Báo cáo BI theo cơ cấu hiện tại và cơ cấu lịch sử | Hiển thị đúng phiên bản hierarchy và thời điểm dữ liệu |
| ORG-11 | Người dùng thuộc đơn vị đã đóng thử truy cập | Quyền cũ bị thu hồi hoặc chuyển theo ngày hiệu lực |
| ORG-12 | Một cost center bị gộp nhưng còn recurring journal | Job tương lai chuyển theo mapping được duyệt, không tạo bút toán trùng |

### 14.2. SIT và UAT khác nhau ở đâu?

- **SIT** kiểm tra dữ liệu và sự kiện chạy qua ERP, HRM, IAM, WMS, BI hoặc hệ thống liên quan; mapping, ngày hiệu lực, retry và trạng thái phải đúng.
- **UAT** để người dùng xác nhận họ thực hiện được công việc theo cơ cấu mới, chứng từ mở có owner, báo cáo hợp lý và quyền đúng vai trò.
- **Finance/Controller** xác nhận ảnh hưởng sổ sách, ngân sách và báo cáo.
- **HR/Manager** xác nhận nhân sự, cơ cấu quản lý và ủy quyền.
- **Security/IT** xác nhận quyền, tích hợp và audit trail.

Bằng chứng cần có test ID, dữ liệu đầu vào, mã tổ chức cũ/mới, ngày nghiệp vụ, ngày ghi nhận, kết quả, log và người xác nhận.

### 14.3. Đối soát trước và sau

Đối chiếu ít nhất:

- Số lượng đơn vị cũ, đơn vị mới và mapping.
- Số nhân viên theo đơn vị, manager và quyền truy cập.
- Số chứng từ mở theo cost center/department.
- Ngân sách, commitment và số dư theo quy tắc được duyệt.
- Số lượng tài sản và tổng giá trị, phân bổ khấu hao tương lai.
- Số lượng giao dịch tích hợp thành công/lỗi/trùng.
- Báo cáo quản trị trước/sau và phiên bản hierarchy.
- Các giao dịch lịch sử có giữ nguyên mã tổ chức gốc.

Không chỉ so tổng tiền toàn công ty. Cần kiểm tra theo từng mã, từng pháp nhân, từng kỳ và từng loại giao dịch để phát hiện sai lệch bù trừ.

## 15. Báo cáo theo cơ cấu lịch sử và cơ cấu hiện tại

Khi cơ cấu thay đổi, lãnh đạo thường muốn xem cả hai góc nhìn:

1. **As-was:** số liệu theo cơ cấu có hiệu lực tại thời điểm giao dịch.
2. **As-is:** số liệu theo cơ cấu hiện tại, dùng để quản trị và so sánh.

Ví dụ báo cáo chi phí năm 2026 có thể hiển thị CC-110 và CC-120 trong tháng 1–6; CC-130 trong tháng 7–12. Một báo cáo quản trị bổ sung có thể quy đổi chi phí tháng 1–6 về CC-130 để so sánh với nửa cuối năm, nhưng cần ghi rõ phương pháp mapping và không thay thế sổ gốc.

### 15.1. Quản lý phiên bản cây tổ chức

Mỗi phiên bản hierarchy cần:

- ID/version và ngày hiệu lực.
- Danh sách node, parent, mã và trạng thái.
- Mapping với phiên bản trước.
- Quy tắc xử lý node gộp/tách.
- Người phê duyệt và change ID.
- Ngày dữ liệu được cập nhật vào BI.
- Cách xử lý báo cáo lịch sử và restatement nếu có.

Nếu báo cáo chỉ dùng cây tổ chức hiện tại để gắn mọi giao dịch lịch sử, người dùng có thể hiểu nhầm hiệu quả hoạt động của đơn vị cũ. Cần cung cấp lựa chọn góc nhìn và chú thích rõ.

## 16. Phân quyền, kiểm toán và lưu trữ bằng chứng

Một thay đổi cơ cấu cần để lại dấu vết đủ để trả lời:

- Ai đề xuất và lý do gì?
- Ai xác minh tác động và ai phê duyệt?
- Mã/quan hệ tổ chức trước và sau là gì?
- Ngày hiệu lực được quyết định và ngày hệ thống cập nhật?
- Giao dịch nào được chuyển owner hoặc mapping?
- Quyền nào được cấp/thu hồi?
- Hệ thống nào đã nhận thay đổi và khi nào?
- Đối soát nào đã thực hiện, sai lệch nào còn mở?

Lưu quyết định, sơ đồ trước/sau, impact assessment, mapping, biên bản kiểm thử, runbook, log và biên bản nghiệm thu theo chính sách lưu trữ. Hạn chế lưu thông tin cá nhân hoặc tài liệu nhạy cảm ngoài phạm vi cần thiết; quyền truy cập bằng chứng cũng phải được kiểm soát.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Đổi tên/mã trực tiếp mà không có ngày hiệu lực | Lịch sử và báo cáo bị diễn giải sai | Versioning và effective dating |
| Chuyển toàn bộ giao dịch cũ sang cost center mới | Mất thông tin cơ cấu tại thời điểm phát sinh | Giữ mã gốc, dùng mapping báo cáo riêng |
| Đóng cost center nhưng còn PO/asset/recurring journal | Giao dịch tương lai bị lỗi hoặc mất owner | Impact assessment và xử lý giao dịch mở |
| Gộp hai phòng ban rồi cấp quyền rộng cho tất cả | Vi phạm nguyên tắc tối thiểu | Rà role theo người, hành động và phạm vi |
| Chỉ cập nhật ERP, quên HRM/WMS/BI | Hệ thống gửi mã cũ hoặc báo cáo không khớp | Danh sách consumer và xác nhận đồng bộ |
| Dùng một mapping cho cả giao dịch cũ và mới | Giao dịch đồng bộ trễ bị đổi mã sai | Quy tắc theo ngày nghiệp vụ và loại giao dịch |
| Chia ngân sách đều khi tách đơn vị | Sai phân bổ và trách nhiệm | Driver và phê duyệt Finance |
| Nhầm thay đổi phòng ban với thay đổi pháp nhân | Sai hợp đồng, hóa đơn, thuế và sổ sách | Phân loại pháp lý trước khi cấu hình |
| Chỉ kiểm tra báo cáo tổng | Chênh lệch chi tiết bị bù trừ | Đối soát theo mã, kỳ và chứng từ |
| Không có owner sau tái cơ cấu | Giao dịch treo, lỗi không ai xử lý | RACI và bàn giao trách nhiệm |

## 18. Bài tập thực hành

### Đề bài

Một doanh nghiệp quyết định gộp hai bộ phận kinh doanh từ ngày **01/07/2026**:

- **CC-110:** Kinh doanh miền Bắc.
- **CC-120:** Kinh doanh miền Trung.
- Đơn vị mới **CC-130:** Kinh doanh khu vực phía Bắc và miền Trung.
- Giao dịch phát sinh đến hết ngày **30/06/2026** đang dùng CC-110 hoặc CC-120.
- Một PO-110 trị giá **120.000.000 đồng** được tạo ngày 20/06, đã nhận hàng trị giá 80.000.000 đồng, còn 40.000.000 đồng chưa nhận.
- Một tài sản cố định đang thuộc CC-120, nguyên giá **600.000.000 đồng**, hao mòn lũy kế **240.000.000 đồng** tại ngày 30/06.
- Một nhân viên đang thuộc CC-110 sẽ chuyển sang CC-130 từ ngày 01/07; người quản lý mới khác người quản lý cũ.
- Một recurring journal phân bổ chi phí dịch vụ hàng tháng đang dùng CC-120.
- WMS có thể gửi thông điệp giao dịch cũ sau ngày 01/07 do đồng bộ trễ.
- Báo cáo BI cần xem được cả cơ cấu tại thời điểm giao dịch và cơ cấu mới.

**Yêu cầu:**

1. Phân loại thay đổi này là đổi tên, đổi mã, gộp đơn vị hay thay đổi pháp nhân. Nêu những điều không được tự suy diễn.
2. Thiết kế mapping CC-110/CC-120 sang CC-130 với ngày hiệu lực và quy tắc giữ lịch sử.
3. Xác định cách xử lý PO-110: số đã nhận, số còn mở, owner sau ngày 01/07, ngân sách và cost center của giao dịch tiếp theo.
4. Đề xuất cách cập nhật tài sản CC-120, gồm người quản lý, vị trí, phân bổ khấu hao tương lai và giá trị lịch sử.
5. Nêu cách xử lý nhân viên, manager, workflow và quyền truy cập từ ngày 01/07.
6. Thiết kế quy tắc cho recurring journal và thông điệp WMS đồng bộ trễ.
7. Lập ít nhất sáu test case SIT/UAT và năm chỉ tiêu đối soát trước/sau cutover.
8. Đề xuất tiêu chí go/no-go và bằng chứng để ký nghiệm thu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1. Phân loại:** đây là gộp hai đơn vị nội bộ thành CC-130; không có dữ kiện cho thấy pháp nhân thay đổi. Không tự đổi company/legal entity, hợp đồng, hóa đơn hoặc mã số thuế.

**2. Mapping:** CC-110 → CC-130 và CC-120 → CC-130 có hiệu lực cho giao dịch mới từ 01/07/2026. Giao dịch đến 30/06 giữ mã gốc; báo cáo quy đổi là view riêng, có version mapping.

**3. PO-110:** đã nhận 80 triệu, còn 40 triệu theo PO. Cần quyết định owner xử lý và ngân sách cho phần chưa nhận; giữ liên kết chứng từ gốc. Không sửa hồi tố phần 80 triệu đã nhận/ghi sổ chỉ vì cơ cấu mới.

**4. Tài sản:** nguyên giá 600 triệu và hao mòn 240 triệu tại 30/06 được giữ nguyên trong lịch sử; giá trị còn lại số học là 360 triệu trước các điều chỉnh khác. Cập nhật cost center/người quản lý/địa điểm theo ngày hiệu lực nếu được duyệt; cách phân bổ khấu hao tương lai do Finance xác nhận. Không ghi giảm/ghi tăng chỉ vì gộp phòng ban.

**5. Nhân viên:** HR xác nhận chuyển CC-130 và manager mới từ 01/07; IAM/ERP cập nhật quyền và workflow; chứng từ đang chờ duyệt có quy tắc chuyển tiếp riêng, không mặc định đổi người duyệt.

**6. Recurring journal:** kiểm tra kỳ phát sinh; giữ lịch sử kỳ trước và đổi cost center cho kỳ từ 01/07 theo phê duyệt. WMS event cũ dùng ngày nghiệp vụ để xác định CC hợp lệ; không đổi mọi CC-110 thành CC-130 chỉ vì thông điệp đến sau.

**7. Test:** giao dịch mới dùng CC-130; báo cáo tháng 6 giữ CC-110/120; PO mở giữ owner và commitment; nhân viên được chuyển quyền; tài sản giữ nguyên giá/hao mòn và đổi phân bổ tương lai đúng; recurring journal tháng 7 dùng CC-130; WMS event trễ vẫn giữ mã đúng theo ngày nghiệp vụ.

**8. Go/no-go:** quyết định cơ cấu và mapping đã ký; giao dịch mở có owner; role/workflow đạt; WMS/HRM/BI nhận mapping; Finance đối soát ngân sách và tài sản; có runbook và bằng chứng kiểm thử. Hồ sơ gồm quyết định, mapping, báo cáo trước/sau, log tích hợp, test result và chữ ký chủ dữ liệu.

</details>

## 19. Checklist phê duyệt thay đổi cơ cấu tổ chức

- [ ] Đã phân loại rõ thay đổi nội bộ hay thay đổi pháp nhân; xác định phạm vi và ngày hiệu lực.
- [ ] Có quyết định chính thức, chủ sở hữu nghiệp vụ và người phê duyệt.
- [ ] Đã kiểm kê tất cả đối tượng tổ chức và tham chiếu bị ảnh hưởng.
- [ ] Có mapping mã cũ–mới, quy tắc gộp/tách và quản lý hiệu lực theo thời gian.
- [ ] Lịch sử giao dịch đã ghi sổ được bảo toàn; không sửa hồi tố thiếu căn cứ.
- [ ] Tất cả giao dịch mở có owner, ngân sách và quy tắc xử lý sau cutover.
- [ ] Nhân sự, manager, workflow và quyền truy cập đã được cập nhật theo ngày hiệu lực.
- [ ] Ngân sách, commitment, recurring journal, tài sản và dự án đã được Finance/owner xác nhận.
- [ ] WMS, HRM, IAM, CRM, payroll, BI và hệ thống vệ tinh đã có mapping/kiểm thử phù hợp.
- [ ] Báo cáo có thể thể hiện cơ cấu lịch sử và cơ cấu hiện tại theo định nghĩa rõ ràng.
- [ ] Có SIT/UAT cho giao dịch trước/sau ngày hiệu lực, giao dịch mở và thông điệp đến trễ.
- [ ] Có runbook, freeze, checkpoint, go/no-go và phương án xử lý lỗi.
- [ ] Đối soát trước/sau theo mã, số dư, quyền, nhân sự và giao dịch đã đạt ngưỡng phê duyệt.
- [ ] Tài liệu, audit trail và biên bản nghiệm thu đã được lưu đúng chính sách.

**Điểm cần ghi nhớ:** thay đổi cơ cấu tổ chức không chỉ là cập nhật cây phòng ban. Nó tác động tới **dữ liệu lịch sử, giao dịch mở, ngân sách, quyền, workflow, tài sản, tích hợp và báo cáo**. Khi có phân loại đúng, ngày hiệu lực, mapping cũ–mới, owner cho giao dịch đang xử lý và kiểm thử theo thời điểm nghiệp vụ, doanh nghiệp có thể áp dụng cơ cấu mới mà vẫn bảo toàn tính đúng đắn và khả năng truy vết của dữ liệu ERP.

