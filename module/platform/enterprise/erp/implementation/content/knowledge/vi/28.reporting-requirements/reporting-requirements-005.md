# Kiểm soát quyền xem dữ liệu theo vai trò hoặc đơn vị

## 1. Mục tiêu và phạm vi kiểm soát

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. ERP tập trung dữ liệu tài chính, mua hàng, bán hàng, kho, sản xuất, nhân sự và hoạt động của nhiều pháp nhân. Báo cáo và dashboard giúp quản lý ra quyết định, nhưng cũng có thể làm lộ dữ liệu nếu người dùng nhìn thấy nhiều hơn phạm vi trách nhiệm của mình.

**Kiểm soát quyền xem dữ liệu (data access control)** là tập hợp chính sách và cơ chế kỹ thuật xác định ai được xem dữ liệu nào, trong ngữ cảnh nào, qua giao diện hoặc kênh nào và với mức chi tiết nào. Bài này tập trung vào việc giới hạn dữ liệu báo cáo theo **vai trò** và **đơn vị tổ chức**, đồng thời xét đến trường dữ liệu nhạy cảm, xuất dữ liệu, drill-down, chia sẻ và truy cập qua API.

Hai câu hỏi phải được giải quyết riêng:

1. **Quyền chức năng:** người dùng được phép mở báo cáo, xem dashboard, drill-down, xuất file, chia sẻ hay quản trị báo cáo?
2. **Phạm vi dữ liệu:** trong báo cáo đó, người dùng được xem dòng dữ liệu của pháp nhân, đơn vị, plant, kho, cost center, khách hàng hoặc nhân viên nào?

Ví dụ, một trưởng bán hàng có thể được quyền xem báo cáo doanh thu nhưng chỉ được xem các đơn hàng thuộc sales organization và nhóm kinh doanh được giao. Một kế toán công ty có thể xem báo cáo công nợ của company code mình phụ trách, nhưng không được xem tài khoản ngân hàng hoặc hồ sơ lương của nhân viên. Cùng một báo cáo, hai người có thể nhìn thấy các tập dòng khác nhau.

**Nguyên tắc:** Quyền xem phải được cấp theo công việc và phạm vi tổ chức có căn cứ, mặc định từ chối khi chưa có quyền rõ ràng, áp dụng nhất quán trên mọi đường truy cập dữ liệu và có thể kiểm tra lại bằng log. Ẩn một nút trên giao diện không đủ để bảo vệ dữ liệu nếu người dùng vẫn có thể truy vấn hoặc tải dữ liệu qua một kênh khác.

## 2. Phân biệt quyền chức năng và quyền trên dữ liệu

### 2.1. Quyền chức năng

Quyền chức năng trả lời người dùng có thể thực hiện hành động nào:

- Mở hoặc chạy báo cáo.
- Xem dashboard và chỉ tiêu tổng hợp.
- Drill-down từ số tổng đến chứng từ hoặc dòng giao dịch.
- Lọc, sắp xếp và lưu biến thể báo cáo.
- Xuất Excel, CSV, PDF hoặc tải dữ liệu qua API.
- Chia sẻ báo cáo, tạo subscription hoặc gửi email định kỳ.
- Tạo, sửa, phát hành hoặc xóa báo cáo.
- Quản trị nguồn dữ liệu, mô hình semantic hoặc chính sách truy cập.

Quyền mở báo cáo không đồng nghĩa với quyền xem mọi dữ liệu trong báo cáo. Tương tự, quyền xem dữ liệu không mặc nhiên bao gồm quyền xuất hoặc chia sẻ dữ liệu.

### 2.2. Quyền phạm vi dữ liệu

Quyền phạm vi dữ liệu giới hạn tập bản ghi mà người dùng được xem. Trong ERP, phạm vi có thể là:

- Company code hoặc pháp nhân.
- Business unit, division hoặc department.
- Sales organization, distribution channel, sales office hoặc territory.
- Plant, warehouse, storage location hoặc production site.
- Cost center, profit center, project hoặc internal order.
- Customer portfolio, supplier group hoặc nhóm hợp đồng.
- Nhóm nhân viên hoặc đơn vị nhân sự được giao quản lý.

Phạm vi có thể được cấp trực tiếp hoặc suy ra từ quan hệ tổ chức đã được phê duyệt. Ví dụ, quản lý vùng có thể xem các sales office trực thuộc vùng; nhân viên kho chỉ xem plant và storage location được giao.

### 2.3. Công thức quyết định truy cập

Một quyết định xem dữ liệu có thể được mô tả khái quát:

\[
\text{Allow} =
\text{Identity active}
\land \text{Function permission}
\land \text{Data scope match}
\land \text{Sensitivity policy}
\land \text{Context valid}
\]

Trong đó:

- Identity active: tài khoản còn hiệu lực và đã xác thực.
- Function permission: vai trò cho phép hành động trên báo cáo/dataset.
- Data scope match: bản ghi thuộc phạm vi người dùng được giao.
- Sensitivity policy: trường dữ liệu phù hợp với phân loại và quyền của người dùng.
- Context valid: phiên, thiết bị, môi trường, mục đích và điều kiện truy cập đáp ứng chính sách.

Nếu một điều kiện bắt buộc không đạt, hệ thống từ chối hoặc giảm mức chi tiết theo chính sách. Không nên để thiếu thuộc tính tổ chức hoặc lỗi tra cứu quyền dẫn đến truy cập rộng hơn.

## 3. Các mô hình kiểm soát truy cập

### 3.1. RBAC – Role-Based Access Control

RBAC cấp quyền thông qua vai trò. Người dùng được gán một hoặc nhiều vai trò công việc; mỗi vai trò chứa tập quyền đã được phê duyệt.

Ví dụ:

| Vai trò | Quyền chức năng điển hình |
|---|---|
| AR Analyst | Xem báo cáo phải thu, tuổi nợ và drill-down hóa đơn trong phạm vi được cấp. |
| AP Specialist | Xem báo cáo phải trả và trạng thái thanh toán trong phạm vi phụ trách. |
| Plant Manager | Xem sản lượng, tồn kho, chất lượng và hiệu suất plant được giao. |
| Sales Manager | Xem doanh thu, đơn hàng và pipeline của vùng/đơn vị được giao. |
| HR Business Partner | Xem một số báo cáo nhân sự trong phạm vi đơn vị được phân công. |
| Executive Viewer | Xem chỉ tiêu tổng hợp toàn doanh nghiệp theo chính sách, có thể bị ẩn trường nhạy cảm. |
| Report Author | Thiết kế báo cáo trên nguồn dữ liệu được phê duyệt; không tự động có quyền xem mọi dữ liệu production. |

Ưu điểm của RBAC là dễ quản lý theo công việc và dễ rà soát. Hạn chế là vai trò có thể tăng nhanh nếu tạo một role cho từng người, từng đơn vị và từng biến thể báo cáo.

### 3.2. ABAC – Attribute-Based Access Control

ABAC quyết định quyền dựa trên thuộc tính của người dùng, tài nguyên, hành động và ngữ cảnh:

- Thuộc tính người dùng: chức danh, department, company code, plant, vùng, loại nhân sự.
- Thuộc tính dữ liệu: pháp nhân, mức độ nhạy cảm, chủ sở hữu, loại chứng từ, ngày hiệu lực.
- Thuộc tính hành động: view, drill-down, export, share hoặc administer.
- Thuộc tính ngữ cảnh: thiết bị, mạng, thời gian, môi trường, trạng thái incident hoặc xác thực tăng cường.

Ví dụ: người dùng có vai trò Sales Manager, thuộc vùng North, chỉ xem đơn hàng có sales territory thuộc North và không được xuất trường thông tin thanh toán. ABAC linh hoạt hơn khi điều kiện phụ thuộc nhiều thuộc tính, nhưng cần quản trị data dictionary và chính sách để tránh các rule khó hiểu.

### 3.3. ReBAC – Relationship-Based Access Control

ReBAC quyết định quyền theo quan hệ giữa người dùng và đối tượng:

- Người quản lý được xem nhân viên thuộc cây quản lý của mình.
- Account manager được xem khách hàng nằm trong danh mục được giao.
- Project manager được xem chi phí và tiến độ của dự án mình quản lý.
- Người phụ trách hợp đồng được xem hồ sơ hợp đồng có quan hệ trách nhiệm.

Quan hệ phải có nguồn chuẩn, ngày hiệu lực và người chịu trách nhiệm. Không suy ra quan hệ chỉ từ tên hiển thị hoặc một trường nhập tự do.

### 3.4. Kết hợp mô hình

Trong thực tế, có thể dùng RBAC để cấp quyền chức năng, ABAC để kiểm tra thuộc tính và ReBAC để mở rộng phạm vi theo quan hệ tổ chức. Ví dụ:

- RBAC: người dùng có quyền xem báo cáo công nợ.
- ABAC: chỉ dữ liệu thuộc company code đang hiệu lực được phép truy cập.
- ReBAC: người dùng là phụ trách danh mục khách hàng liên quan.
- Sensitivity policy: số tài khoản ngân hàng đầy đủ chỉ hiển thị cho nhóm Treasury được phép.

Không cần dùng một mô hình duy nhất cho mọi trường hợp. Quan trọng là chính sách cuối cùng phải nhất quán, có thể giải thích và được kiểm thử.

## 4. Thiết kế vai trò và danh mục quyền

### 4.1. Thiết kế theo trách nhiệm công việc

Vai trò nên phản ánh trách nhiệm ổn định, không chỉ sao chép tên chức danh trên sơ đồ nhân sự. Hai người cùng chức danh có thể có phạm vi tổ chức khác nhau; một người có thể kiêm nhiệm hai vai trò nhưng vẫn phải chịu kiểm soát SoD.

Một role catalog nên có:

- Role ID và tên vai trò.
- Mục đích nghiệp vụ.
- Nhóm người dùng phù hợp.
- Quyền chức năng được cấp.
- Dataset/report được phép truy cập.
- Mức chi tiết và quyền drill-down/export.
- Phạm vi tổ chức được hỗ trợ.
- Chủ sở hữu vai trò và người phê duyệt.
- Điều kiện SoD và role xung đột.
- Ngày hiệu lực, phiên bản và chu kỳ rà soát.

### 4.2. Tách business role và data scope

Nên quản lý riêng:

1. **Business role:** người dùng được làm gì, ví dụ xem AR, xem tồn kho, xem doanh thu.
2. **Data scope:** người dùng được xem dữ liệu của đâu, ví dụ company code 1000, plant P100 hoặc sales territory North.
3. **Field policy:** trường nào được xem đầy đủ, che một phần hoặc bị ẩn.
4. **Channel policy:** có được xuất, chia sẻ, gửi email hoặc gọi API hay không.

Cách tách này giảm việc tạo hàng trăm role như AR-Company1000, AR-Company2000, AR-Company3000 cho cùng một chức năng. Tuy nhiên, việc tách không được làm mất liên kết giữa quyền và phạm vi của từng lần cấp.

### 4.3. Tránh mở rộng quyền do kết hợp nhiều vai trò

Khi người dùng có nhiều role, không được gộp toàn bộ permission thành một tập và toàn bộ scope thành một tập rồi kết hợp tự do nếu các cặp quyền/phạm vi vốn độc lập.

Ví dụ:

- Role Finance Viewer cho phép xem báo cáo tài chính trong company code 1000.
- Role Warehouse Viewer cho phép xem báo cáo tồn kho trong plant P200.

Nếu hệ thống chỉ lấy hợp của quyền chức năng và hợp của phạm vi, người dùng có thể vô tình có quyền xem báo cáo tài chính ở plant P200 hoặc báo cáo kho trong company code 1000. Đây là mở rộng quyền ngoài ý định.

Nên giữ từng grant dưới dạng cặp hoặc bộ:

\[
(\text{Role},\ \text{Permission},\ \text{Scope},\ \text{Conditions})
\]

Mỗi truy vấn phải được đánh giá theo đúng grant có liên quan. Có thể hợp nhất các kết quả được phép sau khi từng grant đã được kiểm tra; không tạo cross-product giữa quyền của role này với phạm vi của role khác.

### 4.4. Kế thừa vai trò và quyền

Role hierarchy có thể giúp tái sử dụng quyền, nhưng cần kiểm soát:

- Vai trò cấp cao kế thừa quyền nào từ vai trò cấp dưới.
- Có kế thừa phạm vi dữ liệu hay chỉ quyền chức năng.
- Quyền bị cấm hoặc nhạy cảm có được kế thừa không.
- Khi role cha thay đổi, ai đánh giá tác động đến role con.
- Có chu kỳ kế thừa hoặc đường cấp quyền không rõ ràng không.

Không để role “Executive” tự động kế thừa mọi quyền quản trị chỉ vì cần xem báo cáo tổng hợp. Quyền xem tổng hợp và quyền truy cập chi tiết là hai quyết định khác nhau.

## 5. Xác định phạm vi theo đơn vị tổ chức

### 5.1. Mô hình tổ chức ERP

Một doanh nghiệp có thể có nhiều chiều tổ chức cùng lúc:

| Chiều tổ chức | Ví dụ | Dữ liệu thường liên quan |
|---|---|---|
| Legal entity/company code | Công ty 1000, 2000 | GL, AR, AP, tài sản, báo cáo pháp nhân. |
| Business unit/division | Retail, Manufacturing | Doanh thu, chi phí, hiệu quả đơn vị. |
| Sales organization/territory | North, South, Key Accounts | Đơn hàng, doanh thu, khách hàng. |
| Plant/site | P100, P200 | Sản xuất, tồn kho, chất lượng, kế hoạch. |
| Warehouse/storage location | WH01, RM01, FG01 | Tồn kho chi tiết và giao dịch kho. |
| Cost center/profit center | CC-OPS, PC-RETAIL | Chi phí, lợi nhuận và ngân sách. |
| Department/management unit | Finance, HR, Procurement | Báo cáo nhân sự, công việc và chi phí. |
| Project/internal order | PRJ-001, IO-220 | Chi phí, tiến độ và ngân sách dự án. |

Một bản ghi có thể thuộc nhiều chiều, ví dụ đơn bán thuộc company code 1000, sales organization S100, plant P100 và profit center PC-01. Chính sách cần chỉ rõ chiều nào kiểm soát báo cáo nào.

### 5.2. Không đồng nhất các chiều tổ chức

Company code không luôn tương đương business unit; plant không luôn tương đương warehouse; department không luôn tương đương cost center. Một đơn vị có thể phục vụ nhiều pháp nhân hoặc một pháp nhân có nhiều đơn vị vận hành.

Không dùng một thuộc tính tổ chức thay cho thuộc tính khác chỉ vì mã hiện tại giống nhau. Mapping tổ chức phải có data owner, ngày hiệu lực và quan hệ cha-con rõ ràng.

### 5.3. Phạm vi trực tiếp và phạm vi kế thừa

Phạm vi trực tiếp được cấp rõ, ví dụ company code 1000. Phạm vi kế thừa được tính từ quan hệ đã được duyệt, ví dụ một quản lý vùng xem các sales office trực thuộc vùng.

Nếu cho phép kế thừa:

- Xác định quan hệ cha-con và hướng kế thừa.
- Xác định có kế thừa xuống toàn bộ cấp dưới hay chỉ một số cấp.
- Xử lý đơn vị chuyển giao, tạm thời hoặc đã ngừng hoạt động.
- Giữ lịch sử hiệu lực để tái lập quyền tại một thời điểm trong quá khứ.
- Không tự động kế thừa quyền quản trị hoặc quyền xuất dữ liệu.

### 5.4. Người dùng phụ trách nhiều đơn vị

Một người có thể được giao nhiều company code, plant hoặc territory. Phạm vi phải thể hiện rõ danh sách và lý do được giao. Nếu người dùng chuyển đơn vị, quyền cũ phải được thu hồi hoặc hết hiệu lực theo ngày chuyển giao; không chỉ thêm phạm vi mới rồi để quyền cũ tồn tại.

Với người thay thế tạm thời, cần ngày bắt đầu/kết thúc, người bàn giao, phạm vi thay thế và phê duyệt của owner. Quyền thay thế không được tự kéo dài khi hết kỳ.

## 6. Chính sách cấp dòng (Row-Level Security)

### 6.1. Khái niệm

Row-Level Security (RLS) giới hạn các bản ghi mà người dùng được truy vấn. Ví dụ cùng một báo cáo AR:

- Kế toán công ty 1000 xem khoản phải thu của company code 1000.
- Kế toán công ty 2000 xem khoản phải thu của company code 2000.
- Trưởng tài chính vùng được xem các công ty thuộc vùng được giao.
- Kiểm toán viên được xem phạm vi đã phê duyệt trong thời gian kiểm toán.

Bộ lọc RLS phải được thực thi ở lớp dữ liệu, semantic model, database hoặc dịch vụ truy vấn có kiểm soát. Chỉ lọc ở giao diện báo cáo không đủ, vì người dùng có thể gọi API, dùng export, drill-through hoặc truy vấn trực tiếp qua kênh khác.

### 6.2. Chính sách mặc định từ chối

Khi người dùng không có grant rõ ràng, thuộc tính đơn vị bị thiếu, mapping không tìm thấy hoặc dịch vụ quyền không hoạt động, mặc định không trả dữ liệu được bảo vệ. Đây là nguyên tắc fail closed.

Không được diễn giải “không xác định company code” thành “tất cả company code”. Không được bỏ qua bộ lọc RLS khi dịch vụ IAM chậm hoặc lỗi. Nếu có chế độ khẩn cấp, nó phải là một policy riêng được phê duyệt, ghi log và hết hạn.

### 6.3. Mẫu logic RLS

Ví dụ giả lập cho báo cáo doanh thu:

~~~~sql
SELECT
    order_id,
    company_code,
    sales_territory,
    net_amount,
    currency
FROM sales_reporting_view
WHERE
    company_code IN (
        SELECT company_code
        FROM user_company_scope
        WHERE user_id = :authenticated_user
          AND valid_from <= :as_of_time
          AND (valid_to IS NULL OR valid_to > :as_of_time)
    );
~~~~

Đây là ví dụ logic để minh họa, không phải câu lệnh dùng trực tiếp cho mọi ERP. Triển khai thật cần kiểm tra danh tính từ token/session tin cậy, quyền truy cập bảng scope, hiệu năng, ngày hiệu lực, multi-role grant và khả năng bypass qua tài khoản kỹ thuật.

### 6.4. Bộ lọc theo nhiều chiều

Một báo cáo có thể cần đồng thời company code và plant:

\[
\text{Visible row} =
\text{Company scope match}
\land \text{Plant scope match}
\]

Tuy nhiên, quan hệ giữa hai chiều phải được định nghĩa. Nếu người dùng được xem company 1000 và plant P200 nhưng P200 thuộc company 2000, không được tự kết hợp hai danh sách độc lập. Phải kiểm tra cặp company–plant hợp lệ theo mapping tổ chức và grant được duyệt.

### 6.5. Tổng hợp phải được lọc trước khi tính

RLS phải áp dụng trước khi tính SUM, COUNT, AVG, tỷ lệ hoặc xếp hạng. Nếu hệ thống tính tổng toàn doanh nghiệp rồi chỉ ẩn chi tiết, tổng số vẫn có thể tiết lộ dữ liệu ngoài phạm vi.

Ví dụ, một trưởng vùng chỉ được xem doanh thu vùng North. Tổng doanh thu phải được tính trên các dòng North được phép xem, không phải tổng toàn doanh nghiệp rồi giấu các dòng khác.

## 7. Bảo vệ cột, trường và mức chi tiết

### 7.1. Column-Level Security

Column-Level Security giới hạn trường dữ liệu người dùng có thể xem. Ví dụ:

- Sales Manager xem doanh thu và chiết khấu, nhưng không xem số tài khoản ngân hàng.
- HR Manager xem số lượng nhân sự và cơ cấu phòng ban, nhưng không xem chi tiết lương ngoài phạm vi được giao.
- AP Analyst xem mã nhà cung cấp và trạng thái hóa đơn, nhưng chỉ thấy một phần thông tin ngân hàng.
- Executive Viewer xem tổng chi phí nhân sự, không xem mức lương từng cá nhân.

Không phải mọi trường trong dataset đều nên được đưa vào semantic model rồi chỉ ẩn trên báo cáo. Trường nhạy cảm nên được giới hạn từ nguồn hoặc lớp dữ liệu phù hợp, tùy kiến trúc.

### 7.2. Masking và tokenization

Có thể áp dụng:

- Che một phần số tài khoản, mã định danh hoặc số điện thoại.
- Thay dữ liệu cá nhân bằng token trong môi trường thử nghiệm.
- Ẩn trường lương, thông tin sức khỏe hoặc dữ liệu nhạy cảm khỏi nhóm không có quyền.
- Hiển thị giá trị tổng hợp thay cho giá trị từng cá nhân.

Masking không thay thế RLS. Nếu người dùng không được xem dòng dữ liệu thì không nên trả dòng đó chỉ với một số trường bị che, trừ khi chính sách cho phép xem sự tồn tại của bản ghi.

### 7.3. Aggregation và nguy cơ suy luận

Ngay cả khi không hiển thị chi tiết, một báo cáo tổng hợp có thể làm lộ thông tin nếu nhóm chỉ có một hoặc hai cá nhân/giao dịch. Ví dụ báo cáo chi phí lương của một phòng ban có một nhân viên có thể tiết lộ mức lương.

Biện pháp có thể gồm:

- Ngưỡng số lượng tối thiểu trước khi hiển thị nhóm.
- Gộp nhóm nhỏ vào nhóm lớn hơn.
- Ẩn chỉ tiêu hoặc áp dụng suppression có kiểm soát.
- Giới hạn khả năng lọc chéo để suy ra giá trị bị ẩn.
- Giới hạn export và truy vấn lặp lại có thể suy luận.

Ngưỡng cụ thể phải được data owner, HR/Finance và bộ phận bảo vệ dữ liệu xác định theo rủi ro; không có một con số phù hợp cho mọi loại dữ liệu.

### 7.4. Masking động và dữ liệu thử

Dynamic masking có thể hiển thị giá trị khác nhau tùy người dùng hoặc ngữ cảnh. Cần kiểm tra masking áp dụng trên:

- Báo cáo tương tác.
- Drill-through và tooltip.
- Export và subscription.
- API, query endpoint và semantic model.
- Cache và dữ liệu tạm.
- Log và công cụ hỗ trợ.

Dữ liệu production khi sao chép sang DEV/TEST/UAT cần được mask hoặc giả lập theo chính sách. Không mặc định người phát triển hoặc nhà cung cấp được xem dữ liệu thật chỉ vì đang hỗ trợ hệ thống.

## 8. Quyền trên báo cáo, dashboard và kênh xuất dữ liệu

### 8.1. Quyền mở báo cáo không đủ

Mỗi report/dataset cần định nghĩa riêng các quyền:

| Hành động | Câu hỏi kiểm soát |
|---|---|
| Discover/open | Người dùng có nhìn thấy và mở được báo cáo không? |
| Run/refresh | Có được chạy truy vấn hoặc refresh dữ liệu không? |
| Drill-down | Có được đi từ chỉ tiêu tổng đến dòng/chứng từ không? |
| Export | Có được tải Excel, CSV, PDF hoặc dữ liệu chi tiết không? |
| Share | Có được chia sẻ link, bookmark hoặc báo cáo cho người khác không? |
| Subscribe/schedule | Có được gửi báo cáo định kỳ qua email hoặc kênh khác không? |
| Build/ad-hoc query | Có được tự tạo báo cáo trên dataset không? |
| Admin | Có được sửa datasource, semantic model, role hoặc RLS không? |

Quyền export và share thường cần kiểm soát chặt hơn quyền xem trên màn hình vì file có thể rời khỏi môi trường ERP và khó thu hồi.

### 8.2. Drill-down và drill-through

Khi người dùng drill-down, chính sách phải được áp dụng lại ở cấp chi tiết. Không để một số tổng hợp được phép mở sang danh sách hóa đơn, khách hàng hoặc nhân viên ngoài phạm vi.

Drill-through phải giữ ngữ cảnh người dùng và scope. Không tin các tham số filter do trình duyệt gửi lên nếu backend không kiểm tra lại. Thay đổi URL hoặc sửa query parameter không được mở rộng phạm vi.

### 8.3. Export và chia sẻ

Trước khi cho phép export, cần xác định:

- Dữ liệu có nhạy cảm hoặc có hạn chế xuất không.
- File chứa dòng/cột nào và có áp dụng cùng RLS/CLS không.
- Có watermark, phân loại, người tải và thời điểm không.
- File lưu ở đâu, thời hạn tồn tại và ai có thể truy cập.
- Có được gửi ra ngoài tổ chức hoặc cho đối tác không.
- Có cần phê duyệt cho export số lượng lớn không.

Chia sẻ link không được biến báo cáo riêng tư thành tài nguyên công khai. Link cần xác thực người nhận, kiểm tra quyền ở thời điểm mở và có thể thu hồi.

### 8.4. Báo cáo định kỳ và email

Subscription phải chạy dưới danh tính và phạm vi được quy định rõ. Không dùng tài khoản dịch vụ toàn quyền để tạo file cho tất cả người nhận nếu không có bộ lọc riêng theo người nhận. Mỗi email hoặc file phải được tạo đúng tập dữ liệu người nhận được phép xem.

Khi người nhận đổi đơn vị hoặc nghỉ việc, subscription và danh sách phân phối phải được rà soát/thu hồi cùng quyền truy cập. Không để file cũ tiếp tục được gửi tự động sau khi người dùng mất quyền.

### 8.5. Cache, extract và dữ liệu dẫn xuất

Cache có thể lưu kết quả truy vấn của người dùng trước. Cần:

- Gắn cache key với identity/scope/policy version hoặc chỉ cache dữ liệu đã được lọc an toàn.
- Không dùng chung cache kết quả cá nhân giữa các người dùng có scope khác nhau.
- Làm mới cache khi role, scope hoặc trạng thái nhân sự thay đổi.
- Áp dụng quyền cho extract, materialized view và dataset trung gian.
- Hạn chế quyền truy cập vào thư mục lưu file tạm.

RLS đúng ở báo cáo nhưng cache/export không an toàn vẫn có thể làm rò rỉ dữ liệu.

## 9. Quản lý danh tính và vòng đời quyền

### 9.1. Nguồn chuẩn của thuộc tính người dùng

Các thuộc tính dùng để quyết định quyền cần có nguồn chuẩn:

| Thuộc tính | Nguồn có thể dùng | Kiểm soát |
|---|---|---|
| User identity | IAM/Identity Provider | Định danh duy nhất, MFA, trạng thái active. |
| Department/manager | HRIS hoặc danh mục tổ chức được duyệt | Cập nhật khi điều chuyển và có ngày hiệu lực. |
| Company code/plant/territory | ERP organizational master hoặc access governance | Owner xác nhận và mapping rõ. |
| Job function/role | Role catalog và workflow IAM | Không suy từ chức danh tự do. |
| Project/customer assignment | Hệ thống quản lý dự án/CRM hoặc owner assignment | Có thời hạn và người chịu trách nhiệm. |
| Employment/contract status | HRIS/vendor management | Tự động khóa khi hết quan hệ. |

Không dùng thuộc tính người dùng tự sửa trong profile để cấp quyền truy cập dữ liệu nhạy cảm.

### 9.2. Joiner–Mover–Leaver

- **Joiner:** nhân sự mới được cấp tài khoản, role và scope theo công việc đã phê duyệt.
- **Mover:** khi chuyển vị trí/đơn vị, đánh giá quyền cũ và mới; thu hồi phạm vi không còn phù hợp, không chỉ cộng thêm quyền.
- **Leaver:** khóa tài khoản, thu hồi role, token, session, subscription và quyền truy cập qua hệ thống liên quan.

Quy trình phải đồng bộ với HRIS/IAM nhưng cần kiểm soát lỗi đồng bộ. Nếu nguồn nhân sự không cập nhật được, cần hàng đợi ngoại lệ và người chịu trách nhiệm; không để tài khoản đã nghỉ tiếp tục truy cập chỉ vì job provisioning thất bại.

### 9.3. Ngày hiệu lực và lịch sử

Phạm vi có thể thay đổi theo thời gian. Cần lưu valid-from/valid-to để biết một người được xem dữ liệu nào tại ngày cụ thể. Điều này quan trọng khi kiểm toán báo cáo lịch sử hoặc tái lập kết quả của kỳ trước.

Không ghi đè lịch sử scope mà không lưu version. Khi người dùng được chuyển từ company code 1000 sang 2000 vào ngày 01/07, cần xác định quyền dữ liệu trước và sau ngày chuyển, cũng như quyền truy cập dữ liệu lịch sử có còn được phép không.

### 9.4. Rà soát quyền định kỳ

Owner cần rà soát:

- Role còn phù hợp với công việc không.
- Phạm vi tổ chức còn đúng không.
- Quyền drill-down/export/share có còn cần thiết không.
- Tài khoản không hoạt động hoặc quyền tạm còn tồn tại không.
- Người dùng có nhiều role gây xung đột hoặc mở rộng phạm vi không.
- Quyền đối tác, tư vấn và tài khoản dịch vụ còn hiệu lực không.

Tần suất rà soát dựa trên độ nhạy và rủi ro. Quyền nhạy cảm, export dữ liệu lớn và quyền quản trị nên được rà soát thường xuyên hơn quyền đọc báo cáo tổng hợp ít nhạy cảm.

## 10. Kiểm soát truy cập chéo đơn vị và ngoại lệ

### 10.1. Truy cập chéo đơn vị

Một số vai trò cần xem nhiều đơn vị, ví dụ:

- CFO hoặc controller xem nhiều pháp nhân.
- Nhóm hợp nhất xem dữ liệu các công ty con.
- Internal Audit xem phạm vi được phê duyệt.
- Nhóm hỗ trợ vận hành cần điều tra nhiều plant.

Quyền rộng phải có lý do, phạm vi và thời hạn. Có thể giới hạn ở báo cáo tổng hợp, không cho drill-down dữ liệu cá nhân hoặc thông tin ngân hàng nếu không cần.

### 10.2. Truy cập thay thế và ủy quyền

Khi một quản lý nghỉ phép, quyền thay thế cần:

- Người ủy quyền và người nhận ủy quyền.
- Phạm vi chức năng và dữ liệu.
- Ngày bắt đầu/kết thúc.
- Hành động nào được thực hiện thay.
- Quy tắc không được ủy quyền tiếp.
- Log và phê duyệt của owner.

Không chuyển toàn bộ role của quản lý sang người thay thế nếu chỉ cần xem một báo cáo hoặc duyệt một nhóm công việc.

### 10.3. Break-glass và quyền khẩn cấp

Nếu cần truy cập dữ liệu ngoài phạm vi trong sự cố, phải dùng quy trình emergency access có ticket, approver độc lập, scope tối thiểu, thời hạn tự thu hồi và hậu kiểm. Không thêm quyền toàn công ty vào tài khoản để xử lý một sự cố của một plant.

### 10.4. Tài khoản dịch vụ và truy vấn kỹ thuật

Tài khoản dịch vụ, tài khoản ETL hoặc công cụ BI có thể truy cập dataset rộng để xử lý dữ liệu. Phải giới hạn:

- Mục đích và luồng dữ liệu được phép.
- Quyền đọc/ghi theo dataset.
- Secret, certificate và thời hạn.
- Môi trường và network path.
- Quyền tạo extract, cache hoặc chia sẻ.
- Log truy vấn và người sở hữu dịch vụ.

Không dùng tài khoản kỹ thuật có quyền toàn doanh nghiệp làm danh tính thực thi cho mọi báo cáo người dùng. Nếu cần truy vấn thay mặt người dùng, phải truyền và xác thực identity/scope theo cơ chế được hỗ trợ, hoặc áp dụng policy tương đương ở backend.

## 11. Kiến trúc thực thi chính sách

### 11.1. Các lớp thành phần

Một kiến trúc logic thường có:

1. **Identity provider/IAM:** xác thực người dùng, trạng thái tài khoản và nhóm/role.
2. **Access governance:** workflow yêu cầu, phê duyệt, chứng nhận quyền và SoD.
3. **Policy decision point (PDP):** đánh giá người dùng, hành động, dữ liệu và ngữ cảnh.
4. **Policy enforcement point (PEP):** thực thi quyết định tại API, semantic layer, database hoặc report service.
5. **Data catalog/classification:** định nghĩa dataset, owner, mức độ nhạy cảm và lineage.
6. **Audit/SIEM:** thu thập sự kiện truy cập, thay đổi quyền và cảnh báo.
7. **Reporting/semantic layer:** cung cấp mô hình dữ liệu và metric có kiểm soát.

PDP quyết định cho phép hay từ chối; PEP phải thực thi quyết định đó ở đường truy cập thực tế. Nếu chỉ có policy trên tài liệu mà không có enforcement, kiểm soát không có hiệu lực.

### 11.2. Luồng quyết định

~~~~mermaid
flowchart TD
    A[Người dùng đăng nhập] --> B[IAM xác thực và cung cấp identity]
    B --> C[Người dùng mở báo cáo hoặc gọi API]
    C --> D[PEP lấy role, scope và context]
    D --> E[PDP đánh giá function, row, column và channel policy]
    E --> F{Được phép?}
    F -- Không --> G[Từ chối hoặc chỉ trả phần dữ liệu được phép]
    F -- Có --> H[Thực thi RLS/CLS tại lớp dữ liệu]
    H --> I[Trả kết quả đã lọc]
    G --> J[Audit event]
    I --> J
    J --> K[Monitoring và rà soát]
~~~~

### 11.3. Fail closed và tính sẵn sàng

Nếu dịch vụ policy không phản hồi, cần quyết định theo rủi ro. Với dữ liệu nhạy cảm hoặc phạm vi tổ chức, mặc định từ chối hoặc chỉ cho phép một read-only cached view đã được lọc và còn hiệu lực nếu kiến trúc có kiểm soát rõ. Không tự bỏ RLS để duy trì dashboard.

Nếu có cache policy, cần version và TTL phù hợp; thay đổi role hoặc scope quan trọng phải làm vô hiệu cache cũ. Cần đo độ trễ thu hồi quyền để xác định rủi ro cửa sổ truy cập còn sót.

## 12. Logging, giám sát và kiểm toán

### 12.1. Sự kiện cần ghi

Log nên bao gồm:

- User ID/service identity và authentication context.
- Report ID, dataset, API hoặc query ID.
- Hành động: open, run, drill-down, export, share, administer.
- Scope/organization context được áp dụng.
- Policy/role version và kết quả allow/deny.
- Thời điểm, session, thiết bị hoặc nguồn truy cập theo chính sách.
- Số dòng/cột hoặc lượng dữ liệu được trả/xuất nếu nền tảng hỗ trợ.
- Lý do từ chối, exception ID và người phê duyệt nếu có.
- Thay đổi role, scope, policy, subscription và phân phối báo cáo.

Không ghi giá trị nhạy cảm đầy đủ vào log nếu không cần. Có thể lưu định danh bản ghi, số lượng và tham chiếu audit thay vì sao chép toàn bộ payload.

### 12.2. Giám sát hành vi bất thường

Các dấu hiệu cần xem xét:

- Người dùng đột ngột truy cập nhiều pháp nhân hoặc plant ngoài thói quen.
- Export dữ liệu lớn hoặc lặp lại trong thời gian ngắn.
- Truy vấn nhiều bộ lọc nhỏ để suy ra nhóm dữ liệu bị ẩn.
- Tải báo cáo ngoài giờ hoặc từ thiết bị/vị trí bất thường theo chính sách.
- Nhiều lần bị từ chối truy cập vào dataset nhạy cảm.
- Role/scope được cấp rồi dùng ngay để tải dữ liệu lớn.
- Tài khoản dịch vụ truy vấn ngoài mục đích hoặc vượt throughput thông thường.

Alert cần có severity, owner điều tra, thời hạn phản hồi và quy trình khóa quyền khi cần. Một cảnh báo không tự động chứng minh vi phạm; phải điều tra theo ngữ cảnh và bằng chứng.

### 12.3. Kiểm toán quyền và dữ liệu

Kiểm toán nên kiểm tra:

- Role catalog có owner và phê duyệt.
- User-to-role và user-to-scope đúng với HR/organization master.
- Policy thực thi giống policy đã duyệt.
- RLS/CLS được áp dụng trên báo cáo, export, API và cache.
- Thay đổi quyền có ticket và lịch sử.
- Quyền tạm hết hạn đúng hạn.
- Log có thể truy vết và không bị người dùng đặc quyền sửa trái phép.
- Báo cáo đã chia sẻ hoặc subscription còn đúng người nhận.

## 13. Kiểm thử và nghiệm thu quyền xem dữ liệu

### 13.1. Ma trận kiểm thử theo vai trò và phạm vi

Không chỉ kiểm thử một người có quyền. Phải kiểm thử cả trường hợp được phép, bị từ chối, giao thoa vai trò và thay đổi tổ chức.

| Persona | Quyền chức năng | Scope dự kiến | Kết quả mong đợi |
|---|---|---|---|
| AR Analyst – Công ty 1000 | Xem AR, drill-down hóa đơn | Company code 1000 | Chỉ thấy AR của 1000; không thấy 2000. |
| Plant Manager – P100 | Xem tồn kho/sản xuất | Plant P100 | Chỉ thấy dữ liệu P100 và storage location hợp lệ. |
| Sales Manager – North | Xem doanh thu và đơn hàng | Territory North | Chỉ thấy khách hàng/đơn hàng thuộc North. |
| Executive Viewer | Xem dashboard tổng hợp | Toàn doanh nghiệp theo policy | Xem KPI tổng hợp; trường nhạy cảm có thể bị ẩn. |
| HR Business Partner | Xem báo cáo nhân sự | Department được giao | Không thấy lương/nhân viên ngoài scope nếu không được cấp. |
| Auditor tạm thời | Xem báo cáo kiểm toán | Pháp nhân/phạm vi và thời hạn được duyệt | Quyền hết hạn sau ngày kết thúc. |
| Report Author | Thiết kế báo cáo | Dataset sandbox được cấp | Không tự động truy cập dữ liệu production không được duyệt. |

### 13.2. Các nhóm test bắt buộc

- **Positive test:** người có quyền xem đúng dữ liệu trong scope.
- **Negative test:** người không có quyền không xem được dữ liệu ngoài scope.
- **Cross-tenant/entity test:** không lộ dữ liệu giữa pháp nhân/tenant.
- **Multi-role test:** nhiều role không tạo cross-product permission-scope.
- **Hierarchy test:** quyền kế thừa đúng cấp và đúng ngày hiệu lực.
- **Column/masking test:** trường nhạy cảm được che/ẩn đúng.
- **Aggregation test:** tổng hợp không làm lộ nhóm quá nhỏ.
- **Drill/export/share test:** mọi đường dẫn giữ nguyên policy.
- **API/direct query test:** không thể bypass bằng cách gọi endpoint hoặc thay tham số.
- **Cache test:** kết quả người dùng trước không rò sang người dùng sau.
- **Lifecycle test:** joiner/mover/leaver và thu hồi scope đúng hạn.
- **Negative provisioning test:** lỗi IAM hoặc thiếu scope không cấp quyền rộng.
- **Audit test:** log cho phép tái dựng ai xem dữ liệu nào, khi nào và qua kênh nào.

### 13.3. Kiểm thử chuyển đơn vị

Ví dụ người dùng chuyển từ company code 1000 sang 2000 vào ngày 01/07:

- Trước ngày hiệu lực: quyền và scope cũ còn hiệu lực theo chính sách.
- Từ ngày hiệu lực: scope mới được kích hoạt; scope cũ bị thu hồi trừ khi có ủy quyền riêng.
- Subscription, cache, export và bookmark được rà soát.
- Log lịch sử vẫn cho phép kiểm toán quyền tại thời điểm trước đó.

Không chỉ kiểm tra màn hình sau khi chuyển; phải kiểm tra API, export, báo cáo đã lưu và cache.

### 13.4. Điều kiện nghiệm thu

Cơ chế được nghiệm thu khi:

- Role catalog, scope model và owner đã được duyệt.
- RLS/CLS được thực thi ở lớp dữ liệu phù hợp.
- Mọi report, export, API, subscription và cache nằm trong phạm vi kiểm soát.
- Test positive/negative và multi-role đạt.
- Chuyển đơn vị, hết hạn và thu hồi quyền hoạt động đúng.
- Log, alert, recertification và exception workflow sẵn sàng.
- Không còn lỗi critical làm lộ dữ liệu ngoài phạm vi.
- Business owner, data owner, security và report owner ký theo trách nhiệm.

## 14. Ví dụ xuyên suốt: báo cáo doanh thu nhiều pháp nhân

### 14.1. Bối cảnh giả định

Một tập đoàn vận hành hai pháp nhân:

- Company code 1000 có sales territory North và South.
- Company code 2000 có sales territory Central.
- Plant P100 thuộc company code 1000.
- Plant P200 thuộc company code 2000.

Các người dùng:

- An là AR Analyst của company code 1000.
- Bình là Sales Manager vùng North.
- Chi là Plant Manager của P200.
- Dũng là Executive Viewer.

Báo cáo doanh thu chứa company code, territory, customer, order, net amount, currency, margin và một số thông tin khách hàng.

### 14.2. Ma trận quyền

| Người dùng | Quyền chức năng | Phạm vi dữ liệu | Giới hạn bổ sung |
|---|---|---|---|
| An | Xem báo cáo công nợ, drill-down hóa đơn | Company code 1000 | Không mặc nhiên xem doanh thu chi tiết hoặc dữ liệu company 2000. |
| Bình | Xem doanh thu và đơn hàng | Territory North trong company 1000 | Không xem South hoặc Central; không xem thông tin ngân hàng khách hàng. |
| Chi | Xem tồn kho và sản xuất | Plant P200 | Không xem plant P100 hoặc dữ liệu tài chính chi tiết ngoài role. |
| Dũng | Xem dashboard tổng hợp | Toàn tập đoàn theo policy | Không drill-down đến thông tin cá nhân hoặc tài khoản nhạy cảm nếu không được cấp. |

An có thể không có quyền mở báo cáo doanh thu dù company code 1000 nằm trong scope AR. Phạm vi dữ liệu không tự tạo quyền chức năng. Bình có quyền mở báo cáo doanh thu nhưng chỉ xem North. Chi có quyền xem báo cáo plant nhưng không được xem dữ liệu của plant khác. Dũng xem KPI tổng hợp, nhưng quyền xem toàn tập đoàn không mặc nhiên là quyền xem mọi dòng.

### 14.3. Kết quả RLS và CLS

Khi Bình mở báo cáo:

- Backend xác thực identity Bình.
- RBAC xác nhận role Sales Manager có quyền mở báo cáo doanh thu.
- Scope policy xác định company code 1000 và territory North.
- RLS lọc các dòng theo cặp company–territory hợp lệ.
- CLS ẩn các trường không thuộc quyền, ví dụ thông tin tài khoản ngân hàng khách hàng.
- Export và drill-down tiếp tục dùng cùng policy.

Nếu Bình sửa filter trên giao diện thành South hoặc gọi API với territory Central, backend vẫn từ chối/không trả các dòng ngoài North. Nếu cache được tạo cho An hoặc Dũng, cache đó không được dùng lại cho Bình nếu chưa bảo đảm cùng identity và policy scope.

### 14.4. Khi Bình được giao thêm South trong một tháng

Owner phê duyệt phạm vi bổ sung North và South từ ngày bắt đầu đến ngày kết thúc. Grant mới có thời hạn; không đổi role Sales Manager. Khi hết hạn, South tự bị thu hồi, subscription và cache được làm mới, log ghi nhận thời điểm thay đổi.

Nếu Bình đồng thời có một role khác chỉ cho phép xem một dataset riêng, hệ thống phải giữ liên kết permission-scope theo từng grant. Không được lấy quyền của role thứ nhất kết hợp với scope của role thứ hai để mở dữ liệu ngoài ý định.

## 15. KPI và báo cáo quản trị quyền

| KPI | Cách đo | Mục đích |
|---|---|---|
| Tỷ lệ role có owner và approval | Role có owner/approval hợp lệ / tổng role đang hoạt động. | Đo chất lượng quản trị role. |
| Tỷ lệ user-scope khớp HR/organization master | Grant scope còn hiệu lực và khớp nguồn chuẩn / tổng grant được kiểm tra. | Phát hiện scope sai hoặc lỗi thời. |
| Số quyền ngoài phạm vi | Số truy cập bị policy từ chối hoặc phát hiện vượt scope. | Theo dõi vi phạm và cấu hình sai. |
| Tỷ lệ thu hồi đúng hạn | Quyền hết hiệu lực đã thu hồi / tổng quyền cần thu hồi. | Kiểm soát mover/leaver và quyền tạm. |
| Tỷ lệ recertification đúng hạn | Role/scope đã được owner xác nhận / tổng mục cần rà soát. | Đo mức độ rà soát quyền. |
| Tỷ lệ report có RLS/CLS được kiểm thử | Báo cáo có policy và test evidence / tổng báo cáo cần bảo vệ. | Đo độ bao phủ. |
| Tỷ lệ export có kiểm soát | Export được ghi log và áp dụng policy / tổng export thuộc phạm vi. | Kiểm soát rò rỉ qua file. |
| Số lỗi cross-scope | Số trường hợp người dùng nhìn thấy dữ liệu ngoài grant. | Chỉ số rủi ro cần hướng về 0. |
| Thời gian thu hồi quyền | Từ lúc thay đổi tổ chức/nghỉ việc đến khi quyền thực sự mất hiệu lực. | Đo độ trễ IAM và cache. |
| Tỷ lệ subscription đúng người nhận | Subscription còn hiệu lực và đúng scope / tổng subscription được rà soát. | Kiểm soát phân phối báo cáo. |

KPI cần có mẫu số, thời kỳ, nguồn log và owner. Không chỉ đo số lần bị từ chối; cần kiểm tra cả việc quyền cấp thừa nhưng chưa bị sử dụng.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ ẩn báo cáo trên giao diện. | Người dùng có thể gọi API hoặc export trực tiếp. | Thực thi policy ở backend/data layer. |
| Coi quyền mở report là quyền xem toàn bộ dữ liệu. | Lộ dữ liệu giữa pháp nhân/đơn vị. | Tách function permission và data scope. |
| Gộp permission và scope độc lập khi có nhiều role. | Tạo cross-product quyền ngoài ý định. | Giữ grant tuple role–permission–scope–condition. |
| Dùng department thay company code/plant. | Sai phạm vi dữ liệu và báo cáo. | Dùng đúng chiều tổ chức theo nghiệp vụ. |
| Dùng một role cho từng cá nhân. | Role explosion, khó rà soát. | Role theo công việc, scope theo assignment. |
| Chỉ lọc chi tiết, không lọc aggregate. | Tổng số có thể tiết lộ dữ liệu ngoài scope. | Áp dụng policy trước khi tính toán. |
| Quên drill-down, export và subscription. | Dữ liệu lộ qua kênh phụ. | Kiểm thử mọi kênh truy cập. |
| Dùng chung cache giữa người dùng. | Rò dữ liệu từ phiên trước. | Cache key theo identity/scope/policy hoặc cache dữ liệu an toàn. |
| Không thu hồi quyền khi chuyển đơn vị. | Người dùng giữ quyền cũ. | JML workflow và recertification. |
| Tài khoản BI/service có toàn quyền. | Bypass policy người dùng. | Least privilege và truyền identity/scope an toàn. |
| Chỉ rà soát role, không rà soát scope. | Role đúng nhưng dữ liệu được xem quá rộng. | Recertify cả function, scope, field và channel. |

## 17. Checklist và bài tập áp dụng

### 17.1. Checklist thiết kế quyền xem

- [ ] Đã tách quyền chức năng, phạm vi dữ liệu, quyền trường và quyền kênh xuất.
- [ ] Role catalog có business purpose, owner, approver và SoD.
- [ ] Mô hình tổ chức phân biệt company code, business unit, sales org, plant, warehouse, cost center và department.
- [ ] Scope có nguồn chuẩn, ngày hiệu lực và lịch sử.
- [ ] Nhiều role không tạo cross-product permission-scope.
- [ ] RLS được thực thi ở backend/data layer và mặc định từ chối.
- [ ] Aggregate, drill-down, API và export đều áp dụng policy.
- [ ] CLS/masking phù hợp mức độ nhạy cảm và vai trò.
- [ ] Subscription, share link, cache và extract không làm rò dữ liệu.
- [ ] Joiner–Mover–Leaver thu hồi role, scope, session và subscription.
- [ ] Tài khoản dịch vụ và công cụ BI có least privilege.
- [ ] Có workflow truy cập chéo đơn vị, ủy quyền và emergency access.
- [ ] Log allow/deny, export, thay đổi quyền và policy version.
- [ ] Có alert, recertification và owner xử lý ngoại lệ.
- [ ] Test positive, negative, multi-role, cross-entity, cache, export và lifecycle đạt.
- [ ] Business owner, data owner, Security và report owner ký nghiệm thu.

### 17.2. Bài tập

Một doanh nghiệp có hai company code: 1000 và 2000. Plant P100 thuộc company 1000; plant P200 thuộc company 2000. Hệ thống có các vai trò:

- Finance Viewer: xem báo cáo tài chính theo company code được giao.
- Warehouse Viewer: xem tồn kho theo plant được giao.
- Sales Manager: xem doanh thu theo territory được giao.
- Executive Viewer: xem dashboard tổng hợp theo policy.

Người dùng Mai được cấp:

- Finance Viewer với scope company code 1000.
- Warehouse Viewer với scope plant P200.

Báo cáo tài chính có dữ liệu company code; báo cáo tồn kho có dữ liệu plant; dashboard tổng hợp có thể trình bày số liệu toàn doanh nghiệp. Một dashboard có drill-down, export Excel và subscription email.

Trong kiểm thử phát hiện:

1. Mai mở được báo cáo tài chính company 1000 và báo cáo kho P200.
2. Một lỗi thiết kế gộp quyền và scope khiến Mai cũng xem được dữ liệu tài chính gắn với plant P200.
3. Dashboard tổng hợp tính tổng toàn doanh nghiệp rồi chỉ ẩn các dòng chi tiết ngoài scope.
4. Mai chuyển sang company code 2000 nhưng cache báo cáo cũ vẫn còn kết quả company 1000.
5. Subscription email vẫn gửi báo cáo theo scope cũ sau ngày điều chuyển.

Hãy trả lời:

1. Vì sao không được gộp permission và scope thành hai tập độc lập? Cách biểu diễn grant nào phù hợp?
2. Mai được phép xem những báo cáo/dữ liệu nào theo hai role đã cấp?
3. Cần xử lý lỗi cross-product permission-scope ra sao?
4. Dashboard tổng hợp phải áp dụng RLS ở bước nào để tránh lộ số tổng?
5. Cần kiểm soát những gì với export, drill-down và subscription?
6. Khi Mai chuyển company code, những quyền, cache và subscription nào cần cập nhật?
7. Nêu các ca kiểm thử để chứng minh không còn truy cập chéo đơn vị.

### 17.3. Gợi ý tự đối chiếu

1. Nếu gộp permission thành {Finance View, Warehouse View} và scope thành {Company 1000, Plant P200}, hệ thống có thể kết hợp sai quyền với phạm vi. Nên giữ grant tuple gồm role, permission, scope và điều kiện; đánh giá từng grant riêng.
2. Mai được xem báo cáo tài chính của company 1000 và báo cáo tồn kho của plant P200 theo đúng role tương ứng. Mai không tự động được xem báo cáo tài chính của company 2000 hoặc dữ liệu tài chính gắn với P200 chỉ vì plant này nằm trong một grant khác.
3. Sửa policy để permission tài chính chỉ đi cùng company scope 1000; permission kho chỉ đi cùng plant scope P200. Kiểm thử cả query trực tiếp và API, không chỉ giao diện.
4. Lọc các dòng được phép ở data/semantic layer trước khi tính SUM/COUNT/AVG hoặc chỉ tiêu tổng hợp. Nếu dashboard có policy riêng cho Executive Viewer, phải kiểm soát rõ role và scope đó; không dùng tổng toàn doanh nghiệp làm fallback.
5. Drill-down phải giữ RLS/CLS; export chỉ được tạo trên tập dòng/cột được phép, có log và kiểm soát chia sẻ; subscription phải chạy theo identity/scope hợp lệ của từng người nhận hoặc policy phân phối được phê duyệt.
6. Thu hồi scope company 1000 theo ngày hiệu lực, cấp scope mới theo phê duyệt, vô hiệu cache cũ, đánh giá bookmark/export và cập nhật hoặc hủy subscription. Lưu lịch sử để kiểm toán quyền trước ngày chuyển.
7. Test Finance 1000 cho phép, Finance 2000 từ chối; Warehouse P200 cho phép, P100 từ chối; kết hợp multi-role không mở cross-product; API/filter tampering không bypass; aggregate không lộ; export/drill-down/subscription giữ policy; cache không rò; mover/leaver thu hồi đúng hạn.

**Điểm cần ghi nhớ:** Kiểm soát quyền xem dữ liệu phải kết hợp quyền chức năng với phạm vi tổ chức, mức độ nhạy cảm và kênh truy cập. RBAC giúp cấp quyền theo công việc; ABAC/ReBAC giúp đánh giá thuộc tính và quan hệ; RLS/CLS thực thi giới hạn ở cấp dòng và trường. Khi người dùng có nhiều vai trò, phải giữ đúng liên kết giữa từng quyền và phạm vi để tránh mở rộng ngoài ý định. Mọi báo cáo, tổng hợp, drill-down, export, API, cache và subscription đều phải tuân thủ cùng chính sách, có log và được rà soát khi nhân sự hoặc tổ chức thay đổi.
