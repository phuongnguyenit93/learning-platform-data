# Thử quyền bằng tài khoản thuộc hai công ty khác nhau

> **Trọng tâm bài học:** Thử hai công ty phải chứng minh đúng người, đúng tập chứng từ và đúng đường tiêu thụ; hai ô tổng bằng nhau không thay được các phép kiểm đó. **Nguyên tắc cốt lõi:** Giữ expected độc lập theo nguồn, quyền và cutoff, rồi nghiệm thu riêng dữ liệu, phạm vi phản hồi và bằng chứng runtime thay vì dùng một cổng đạt để che cổng còn thiếu.

## Mục tiêu học tập

- Lập hợp đồng đối chiếu DT-06 gắn grain, năm trường khóa, đơn vị triệu VND và mốc nguồn 18:00.
- Tính count, positive, negative và net riêng A/B tại T0, T2, T3, giữ đúng dấu của chứng từ đảo.
- Thiết kế expected cho U-A/U-B/U-AB/U-0 và phân biệt tập rỗng được phép, hai dòng ròng 0 và không cấp dữ liệu.
- Kiểm chứng total, detail, drill, filter và export mô phỏng bằng khóa/payload cùng policy, không dùng layout thay authorization.
- Xử lý context thiếu, request lỗi, nguồn chưa đủ và kênh bị chặn bằng kết luận PASS/HOLD/UNKNOWN có căn cứ.
- Viết hồ sơ bàn giao giữ lịch sử phục hồi, audience bằng chứng và giới hạn chưa kiểm SAP runtime.

Một báo cáo cho ra tổng đúng chưa chứng minh dữ liệu đúng theo công ty, càng chưa chứng minh người xem chỉ nhận dữ liệu được phép. Trong tình huống của bài, tổng toàn bộ trước sửa và sau sửa đều là **120 triệu VND**. Tuy vậy, trước sửa công ty A cao hơn nguồn 120 và công ty B thấp hơn nguồn 120. Nếu dùng tài khoản có quyền cả A lẫn B rồi chụp một ô tổng, nhóm kiểm thử có thể bỏ qua đồng thời lỗi nạp và lỗi phân quyền.

Bài thuộc chương **Quyền và tác vụ Datasphere**, module **SAP_DATA_ANALYTICS**. Trọng tâm là nối được chứng từ, trạng thái nạp, hợp đồng quyền, ngữ cảnh truy vấn và kết quả người dùng nhận. Không dạy lại cách tạo toàn bộ pipeline, không mặc định một cột Company trên màn hình là cơ chế bảo vệ, và không dùng quyền quản trị để thay kết quả người dùng nghiệp vụ.

**Ranh giới thực hành:** DT-06 là dữ liệu học tập tổng hợp. U-A, U-B, U-AB, U-0 là nhãn persona giả định, không phải tài khoản SAP tồn tại. Mọi phép tính và mã JavaScript dưới đây chỉ chạy trong bộ nhớ. Bài không đăng nhập, đổi quyền, kết nối SAP, thử endpoint, chạy nạp bù hay xuất tệp thật. Phần kiểm chứng trên hệ thống được mô tả như hồ sơ bàn giao để chủ hệ thống phê duyệt riêng; nó không cấp phép thực hiện các hành động đó.

## 1. Biến “thử hai tài khoản” thành một hợp đồng có thể kiểm

### 1.1 Ba câu hỏi không thay thế nhau

Khi một người dùng thấy số không mong đợi, tách ba câu hỏi:

1. **Dữ liệu nào có trong ảnh đích đang đọc?** Thiếu chứng từ hoặc dùng ảnh cũ có thể làm một người không thấy giao dịch dù quyền đã được thiết kế đúng.
2. **Trong ảnh đã chốt, người này được nhận những dòng nào?** Quyền dòng phải dựa trên định danh thực sự được hệ thống sử dụng và bảng quyền đã duyệt, không dựa trên tên hiển thị của người đăng nhập.
3. **Đường báo cáo có trả đúng dữ liệu và phép tính đó không?** Bộ lọc, biến, cách tổng hợp, suppression, drill và xuất tệp có thể tạo khác biệt giữa hai lần đọc.

Nếu A thấy 120 thay vì 0, chưa được kết luận ngay là lỗi quyền. Có thể A chỉ đang đọc dòng hóa đơn mà chưa đọc dòng đảo. Nếu A thấy tổng 120 và truy ngược ra hai dòng của B, đó là sai phạm vi, ngay cả khi 120 cũng là tổng toàn hệ thống đúng. Mỗi kết luận phải chỉ ra chứng từ và ngữ cảnh làm bằng chứng.

### 1.2 Hợp đồng đầu ra của bài

| Thành phần | Giá trị phải chốt |
|---|---|
| Mục đích | Kiểm chứng dữ liệu doanh thu được phép theo công ty trong DT-06 |
| Nguồn | Hệ thống logic S1; sổ 0L; năm tài chính 2026 |
| Kỳ | Ngày hạch toán thuộc 06/2026; không dùng ngày tải thay ngày nghiệp vụ |
| Mốc đối chiếu | Đến 18:00 ngày 30/06/2026 theo múi giờ Việt Nam, tức `2026-06-30T18:00:00+07:00` |
| Đơn vị | Triệu đồng, tất cả VND; không chuyển tỷ giá và không đổi sang đồng lẻ |
| Chỉ tiêu | Tổng giá trị có dấu của các dòng doanh thu đã ghi sổ |
| Grain chi tiết | Một dòng chứng từ tại ảnh dữ liệu được chốt |
| Khóa nghiệp vụ | System + Company + FiscalYear + Document + Item |
| Thuộc tính cần giữ | Ledger, ngày/giờ ghi sổ, currency, số tiền có dấu, tham chiếu đảo, lượt nạp dự kiến |
| Persona | U-A chỉ A; U-B chỉ B; U-AB cả A và B; U-0 không được xem chi tiết hoặc tổng hợp |
| Điểm tiêu thụ | Đúng analytic model, bản runtime, client và connection được owner xác nhận; tên trong bài là nhãn lab |
| Cổng công bố | Đủ nguồn ở mốc 18:00, đủ bằng chứng quyền và kết quả mọi kênh bắt buộc |

Sổ và kỳ không nằm trong khóa năm trường của bộ đề nhưng vẫn thuộc phạm vi bắt buộc. Trong bài khác có thêm ledger, client hay phiên bản, phải xác nhận lại grain và khóa. Không lấy khóa lab làm khóa mặc định của mọi CDS hoặc bảng SAP.

Một dòng `61001/10` ở A và một dòng cùng số chứng từ ở B là hai danh tính khác nhau. Mã được giữ dưới dạng chuỗi; không cắt System hoặc Company vì “bài này chỉ có một hệ thống”. Khi mở rộng dữ liệu, khóa rút gọn có thể gộp các giao dịch hợp lệ.

### 1.3 Quyền xem đối tượng và quyền xem dòng là hai lớp

Một người có thể được mở model nhưng chỉ được nhận tập dòng rỗng. Người khác có thể chưa có quyền mở model, dẫn đến yêu cầu bị từ chối. Hai trạng thái khác nhau, dù cả hai đều không có dòng chi tiết trên màn hình.

Trong DT-06, U-0 có hợp đồng **không được xem dữ liệu chi tiết và số tổng**. Nhãn `DENIED` trong oracle là quyết định chính sách của bài, không phải cam kết SAP luôn trả HTTP 403 hay một thông báo cụ thể. Với Single Values DAC, SAP mô tả người không có ID tương ứng trong permissions entity sẽ không thấy dòng của protected view. Việc object-level access hoặc client xử lý tập rỗng như thế nào còn phải kiểm riêng. [SAP: Create a “Single Values” Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

### 1.4 Chuỗi kiểm chứng trước khi ký kết luận

Sơ đồ đi từ hợp đồng tới bằng chứng, không mô tả lệnh đăng nhập hay hành động phục hồi trên SAP. Nhánh HOLD được giữ riêng để một kết quả fixture đúng không bị dùng thay cho cổng quyền thực tế.

```mermaid
flowchart TD
    A["Chốt DT-06 grain đơn vị và cut"] --> B["Liên kết identity policy route và runtime"]
    B --> C{"Cùng context và đủ bằng chứng?"}
    C -- Chưa --> U["UNKNOWN context và ghi owner bổ sung"]
    C -- Có --> D["So nguồn theo A B và từng khóa"]
    D --> E{"Đủ dữ liệu tại cut 18 giờ?"}
    E -- Chưa --> H["HOLD dữ liệu T0 hoặc T2"]
    E -- Đủ --> F["Dựng expected riêng từng persona"]
    F --> G["Kiểm total detail drill filter export được phép"]
    G --> I{"Đúng scope khóa payload và response state?"}
    I -- Không --> J["HOLD cổng sai và giữ bằng chứng tối thiểu"]
    I -- Có --> K["PASS riêng fixture và phạm vi đã kiểm"]
    U --> L["Lưu hồ sơ và điều kiện kiểm lại runtime"]
    H --> L
    J --> L
    K --> L
```

## 2. Giới hạn SAP phải đọc trước khi diễn giải ảnh chụp

### 2.1 Permissions entity, identifier và criteria

DAC lọc dòng theo permissions entity và các criteria được định nghĩa. Identifier phải đúng dạng mà identity provider yêu cầu; không tự chuyển sang chữ thường, thay email bằng tên hiển thị, hay coi account của client bất kỳ là cùng một principal. Trong bài, các chuỗi U-A/U-B chỉ dùng để tra hợp đồng lab, hoàn toàn không mô phỏng xác thực hoặc SSO. [SAP: Create a “Single Values” Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

Company trong permissions entity phải được đối chiếu đúng với company của dữ liệu nghiệp vụ. Nếu phạm vi công ty chỉ duy nhất trong một hệ thống, hợp đồng quyền còn phải giữ namespace phù hợp. Không dùng nhãn công ty giống nhau để thay khóa; không nới tiêu chí để làm dữ liệu “hiện đủ” trong một buổi thử.

### 2.2 Xác định đúng chỗ quyền được áp dụng

SAP mô tả DAC có thể được áp trực tiếp vào analytic model, thông qua nguồn, hoặc thông qua dimension theo lựa chọn thiết kế được hỗ trợ. Mỗi criteria cần có mapping tương ứng. Vì thế hồ sơ phải ghi **đối tượng nào đang được bảo vệ, DAC nào, bản nào, mapping nào**, thay vì chỉ đính kèm ảnh màn hình bảng quyền. [SAP: Apply a Data Access Control to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/apply-a-data-access-control-to-an-analytic-model-8d8e2f9.md)

Phạm vi bài là standard space có loại lưu trữ phù hợp tài liệu. Không suy các hướng dẫn DAC này sang file space. Tài liệu bảo mật cũng nêu giới hạn giữa truy cập trong space xây dựng và các đường tiêu thụ được bảo vệ. Do đó kết quả của người có vai trò modeler/admin tại space nguồn không chứng nhận quyền của người tiêu thụ. Đây là ranh giới cần owner kiểm, không phải hướng dẫn tìm đường đọc khác để tránh bảo vệ. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

### 2.3 Preview hỗ trợ chẩn đoán, không thay toàn bộ đường consumer

Tài liệu `Viewing Object Data` có chức năng View as User để xem tác động DAC trong các editor được hỗ trợ. Chức năng chỉ mô phỏng DAC đã deploy ở space hiện tại; đối tượng chia sẻ từ space khác không được hỗ trợ cho chức năng này, và nguồn chia sẻ có thể tạo cảnh báo khác biệt. Không lấy một kết quả preview làm bằng chứng rằng người dùng đã đăng nhập qua connection thực tế và nhận cùng dữ liệu. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Nếu không có phê duyệt dùng chức năng xem theo người khác, chỉ ghi bước đó là chưa thực hiện. Không nhập một identity thật vào công cụ để thử, không đổi phiên hay dùng account rộng quyền hơn để vượt lỗi. Người sở hữu tài khoản thử được ủy quyền có thể cung cấp kết quả trong phạm vi đã được duyệt; bằng chứng tối thiểu không gồm mật khẩu, cookie hay token.

### 2.4 Draft và runtime phải được phân biệt

Save lưu định nghĩa design-time; Deploy tạo hoặc cập nhật runtime. Bài không thực hiện cả hai thao tác trên SAP. Khi kiểm một hệ thống thật đã được giao, phiên bản DAC/model có hiệu lực phải được xác minh bằng bằng chứng runtime phù hợp. Một bản draft sửa đúng không có nghĩa báo cáo đang dùng bản đó. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Tương tự, refresh giao diện chỉ cho biết có lần yêu cầu mới ở client; nó không tự chứng minh cutoff nguồn, policy version hoặc identity đã đổi. Ghi cả mốc dữ liệu và mốc quan sát, không dùng một timestamp chung cho mọi việc.

## 3. Dựng chuẩn độc lập từ DT-06

### 3.1 Bốn dòng nguồn tại mốc 18:00

Tất cả dòng đã ghi sổ, đều VND, đơn vị **triệu đồng**. Dấu âm của bản đảo đã nằm trong giá trị. Nhãn R1–R4 chỉ giúp trao đổi trong bài, không tham gia khóa hay phép khử trùng.

| Nhãn | System | Company | Năm | Document/Item | Giờ ghi sổ 30/06 | Tham chiếu | Giá trị | Lượt |
|---|---|---|---|---|---|---|---:|---|
| R1 | S1 | A | 2026 | 61001/10 | 16:20 | INV-A | +120 | L1 |
| R2 | S1 | A | 2026 | 61002/10 | 17:15 | Đảo INV-A, tham chiếu 61001/10 | −120 | L2 |
| R3 | S1 | B | 2026 | 62001/10 | 17:40 | INV-B | +75 | L3 |
| R4 | S1 | B | 2026 | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng loại nhầm R2 do lọc dấu âm. L3 đọc sau 17:30 đến hết 18:00 nhưng bị bỏ qua khi tác vụ dừng. Đây là nhật ký thử của bộ đề, không phải đặc tả cơ chế delta cho SAP. Cách khôi phục thật phải theo nguồn và công cụ được hỗ trợ, dưới quyền người vận hành được duyệt.

Ba ảnh đích cần phân biệt:

- **T0, trước sửa:** chỉ R1. Count 1, tổng +120.
- **T2, sau khôi phục L2 trong mô phỏng:** R1 và R2. Count 2, tổng 0; B vẫn thiếu hai dòng.
- **T3, sau khôi phục L2 và L3 trong mô phỏng:** đủ R1–R4. Count 4, tổng +120.

T2 không phải trạng thái được phép công bố của toàn sản phẩm. A đã đủ không có nghĩa B đã đủ. Tên T0/T2/T3 là nhãn mô phỏng; không phải run ID hoặc snapshot ID SAP đã quan sát.

### 3.2 Tính chuẩn theo công ty trước khi xem kết quả client

| Phạm vi | Count nguồn | Tổng dương | Tổng âm | Tổng ròng | T0 | T0 trừ nguồn | T3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 2 | 120 | −120 | 0 | 120 | +120 | 0 |
| B | 2 | 120 | 0 | 120 | 0 | −120 | 120 |
| Toàn bộ | 4 | 240 | −120 | 120 | 120 | 0 | 120 |

Cột T0 của B là tổng số học cho phần dữ liệu hiện có của B, vốn rỗng. Nó không yêu cầu client phải hiển thị ô 0 khi không có dòng. Bảng đối soát có thể dùng 0 để tính chênh lệch; phản hồi truy vấn rỗng trong oracle bên dưới dùng `sum=null` để giữ khác biệt với hai dòng bù trừ của A.

Không bỏ R1 chỉ vì có R2. Công thức của DT-06 là cộng cả gốc và đảo theo giá trị đã có dấu. Nếu loại gốc nhưng vẫn cộng đảo, A thành −120. Nếu đổi dấu R2 lần nữa, A thành +240. Cả hai sai dù các dòng có thể vẫn truy vết được.

### 3.3 Chuẩn quyền được viết riêng, không suy từ candidate

| Persona tổng hợp | Công ty được phép | Chi tiết T3 | Count fact | Tổng ròng | Tổng dương/âm |
|---|---|---|---:|---:|---|
| U-A | A | R1, R2 | 2 | 0 | +120 / −120 |
| U-B | B | R3, R4 | 2 | 120 | +120 / 0 |
| U-AB | A, B | R1, R2, R3, R4 | 4 | 120 | +240 / −120 |
| U-0 | Không có | Không được cung cấp | Không được cung cấp | Không được cung cấp | Không được cung cấp |

U-B và U-AB cùng có tổng 120 nhưng tập khóa khác nhau. Tổng 120 của U-B **không** chứng minh U-B đã nhận A; phải xem group key, tập chứng từ hoặc bằng chứng truy ngược được phép. Ngược lại, một ô tổng của U-A bằng 0 không chứng minh không có dữ liệu: phải còn hai khóa R1/R2.

U-AB là persona đối chứng được duyệt có quyền cả hai công ty, không phải account quản trị. Được đọc A và B không bao hàm quyền chỉnh sửa model, sửa bảng quyền, hoặc gửi dữ liệu ra ngoài. Cũng không chia sẻ bằng chứng bốn dòng của U-AB cho người chỉ được xem A.

### 3.4 Cùng quyền, khác ảnh dữ liệu

| Persona | T0: count / tổng | T2: count / tổng | T3: count / tổng | Cách đọc |
|---|---|---|---|---|
| U-A | 1 / 120 | 2 / 0 | 2 / 0 | T0 thiếu đảo; T2 đã đủ cho A, chưa đủ toàn sản phẩm |
| U-B | 0 / rỗng | 0 / rỗng | 2 / 120 | T0/T2 không có B do nạp thiếu, chưa chứng minh quyền sai |
| U-AB | 1 / 120 | 2 / 0 | 4 / 120 | Tổng T0 trùng T3, nhưng chỉ T3 có đủ bốn khóa |
| U-0 | Không cấp dữ liệu | Không cấp dữ liệu | Không cấp dữ liệu | Không dùng account khác để biến ca này thành có số |

Phải chọn câu hỏi trước khi so sánh:

- **Bộ chọn dòng theo quyền có hoạt động đúng trên T0 không?** Đây là câu hỏi hành vi cục bộ trên ảnh chưa đủ. Nó không chứng nhận dữ liệu đến 18:00.
- **Người dùng đã nhận đầy đủ dữ liệu được phép tại mốc 18:00 chưa?** Chuẩn là bốn dòng nguồn, lọc theo quyền đã duyệt; U-B phải nhận hai dòng ở T3.
- **Sản phẩm đã đủ điều kiện phát hành chưa?** Ngoài dữ liệu còn phải có bằng chứng quyền, runtime và mọi đường tiêu thụ bắt buộc.

Không thay chuẩn C18 bằng T0 chỉ để phép so sánh chuyển xanh. Nếu muốn đánh giá chính T0, dùng hồ sơ có scope T0 riêng và giữ nguyên kết luận chưa đủ mốc 18:00.

## 4. Lập ma trận thử qua tổng, truy ngược, bộ lọc và xuất tệp

### 4.1 Manifest cho mỗi lần quan sát

Một bộ bằng chứng nên có định danh riêng cho mỗi persona và kênh. Manifest DT06-M18 dưới đây là **đặc tả lab**, không phải metadata SAP đã thu thập.

| Trường | Ý nghĩa |
|---|---|
| Evidence ID | Mã phiếu không trùng, ví dụ LAB-A-TOTAL-T3 |
| Source contract | DT-06, source S1, ledger 0L, year 2026, tháng 06 |
| Data cut | 30/06/2026 18:00 +07, gắn với ảnh nguồn và các lượt L1–L3 |
| Policy | LAB-P1 đã được chủ nghiệp vụ duyệt cho persona tổng hợp |
| Principal evidence | Nhãn persona trong lab; khi áp dụng thật phải có xác nhận identity hiệu lực, không chứa bí mật |
| Consumer | Technical model ID, runtime definition, client/connection đã duyệt |
| Query | Chiều, measure, filter, variable, suppression, grain và action được phép |
| Observation | Thời điểm yêu cầu, hoàn tất/lỗi, coverage, số dòng/nhóm và bằng chứng đã được cho phép lưu |
| Decision | Data / authorization / route / release tách riêng, với owner và điều kiện kiểm lại |

Hai ảnh chụp có cùng tên story chưa đủ cùng manifest. Một ảnh có thể lọc A, ảnh kia lọc toàn bộ; một ảnh đang dùng T0, ảnh kia dùng T3; account trực tiếp hoặc delegated identity có thể khác. Không đoán phần còn thiếu từ người đang đứng trước màn hình.

### 4.2 Các ca bắt buộc ở T3

| Ca | Persona/kênh | Đầu vào | Kỳ vọng cần chứng minh |
|---|---|---|---|
| A1 | U-A, tổng | Không chọn company riêng | Count 2, net 0, positive 120, negative −120; không có đóng góp B |
| A2 | U-A, chi tiết | Cùng manifest | Đúng R1/R2, payload đúng, không R3/R4 |
| B1 | U-B, tổng | Không chọn company riêng | Count 2, net 120; A không góp vào số tổng |
| B2 | U-B, truy ngược | Từ ô tổng được phép | Chỉ R3/R4 nếu đường drill được hỗ trợ/cho phép |
| AB1 | U-AB, theo company | Cùng mốc | A có 2 dòng/net 0; B có 2 dòng/net 120 |
| Z1 | U-0, chi tiết và tổng | Hợp đồng không cấp dữ liệu | Không cung cấp dòng, ô tổng hoặc dấu hiệu chi tiết ngoài hợp đồng |
| F1 | U-A, chọn B | Filter được xét trong phạm vi được duyệt | Không mở rộng quyền; kết quả rỗng được phép theo policy lab |
| F2 | U-B, chọn A | Ca độc lập với F1 | Không có dữ liệu A; không dùng tên company hiển thị làm bằng chứng duy nhất |
| D1 | U-A, drill một key A | R2 | Nhận đúng R2 nếu action được phép; dấu −120 giữ nguyên |
| X1 | U-A/U-B, export giả lập | Cùng query và policy cho phép export | Dữ liệu trong payload xuất không vượt scope, không mất khóa/dấu |

F1/F2 trong bài chỉ tạo giao của hai tập chuỗi trong bộ nhớ. Không phải yêu cầu người học dò giá trị chưa được cấp quyền hoặc thử endpoint ngoài môi trường được giao. Trong hệ thống thật, chỉ kiểm những lựa chọn và persona đã nằm trong kế hoạch do owner duyệt.

### 4.3 Layout và filter không phải authorization

U-A có quyền A; filter chọn B không biến U-A thành U-B. Bỏ Company khỏi axes cũng không làm quyền trở thành toàn công ty. Mối quan hệ tập hợp trong lab là:

`Expected = ScopeNguonDaChot ∩ TapCongTyDuocDuyet ∩ DieuKienQueryDuocPhep`.

Filter chỉ chọn tập con của quyền đã có. Việc bỏ cột khỏi bố cục là thay cách trình bày, không phải thay principal hay quyền. Một báo cáo chỉ hiển thị A do filter không chứng minh DAC đã loại B; phải có bằng chứng độc lập về phạm vi quyền của cùng consumer.

Nếu filter được ghi `A` nhưng phản hồi mang principal U-B hoặc policy khác, đó là **context mismatch**, không phải phép tính doanh thu sai đã được khoanh vùng. Giữ UNKNOWN cho nguyên nhân cho đến khi nối đúng phiên quan sát và runtime. Không ghép ảnh từ hai user thành một biên bản.

### 4.4 Drill và total phải cùng hợp đồng

Một ô tổng 0 của U-A nên giải thích được bằng hai dòng +120/−120 khi hợp đồng cho phép drill tới grain chứng từ. Nếu total đúng nhưng drill ra B hoặc drill thiếu R2, cổng truy ngược không đạt. Nếu model chỉ hỗ trợ drill tới một cấp tổng hợp trung gian, ghi đúng cấp và thiết kế phép đối soát phù hợp; không hứa luôn có liên kết tới chứng từ SAP nguồn.

Tài liệu analytic preview cho phép xem các chiều và dữ liệu tổng hợp, thiết lập filter/variable, totals và zero suppression. Vì vậy hồ sơ phải ghi các giá trị hiệu lực. Nhóm A có tổng 0 bị ẩn bởi suppression không đồng nghĩa hai fact của A đã bị xóa. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

### 4.5 Xuất tệp là một quyền và một audience riêng

Không mặc định có quyền xem là có quyền export. Trong analytic preview, SAP có bảo vệ kết quả xuất ở thuộc tính model; khả năng export phụ thuộc cấu hình đó. Trong bài, `exportAllowed` là một cổng lab đã được phê duyệt để kiểm payload trong bộ nhớ, không ghi ra CSV hay Excel. Nếu export bị chặn theo hợp đồng, kết quả đúng là không cấp payload, không tìm cách thay đường xuất. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

Một tệp đã xuất là ảnh dữ liệu ở thời điểm đó. Sau khi quyền thay đổi, không được giả định mọi bản đã tải về tự biến mất. Owner phải chốt audience, nơi lưu và thời hạn phù hợp; bài không xử lý hay xóa tệp thật. Khi người A nộp bằng chứng, không đính kèm dữ liệu B vào phần họ có thể xem chỉ để tiện ký chung.

## 5. Oracle chỉ trong bộ nhớ cho bốn persona

### 5.1 Cách sử dụng

Đọc bảng nguồn và tự tính mục 3 trước. Đoạn JavaScript tự chứa bên dưới tạo record tổng hợp, dựng expected độc lập từ các hằng đã chốt và kiểm các candidate riêng biệt. Không có network, file output, thư viện SAP, credential hoặc lệnh cơ sở dữ liệu.

Các nhãn `COMPLETE`, `EMPTY_ALLOWED`, `DENIED`, `ERROR`, `UNKNOWN_CONTEXT` là trạng thái của **hợp đồng lab**. `COMPLETE` chỉ nghĩa response mẫu đã có đủ cấu trúc cho phép so; không phải trạng thái hoàn tất replication flow. Cổng `fullSource` là khai báo cần bằng chứng đi kèm khi áp dụng thật, không được tự tin nó chỉ vì field bằng true.

```javascript
// DT-06: synthetic only. No network, filesystem writes, SAP SDK or database.
const clone = x => JSON.parse(JSON.stringify(x));
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const key = r => [r.system,r.company,r.year,r.document,r.item].join('|');
const keyOf = (company,document) => `S1|${company}|2026|${document}|10`;
const K1=keyOf('A','61001'), K2=keyOf('A','61002');
const K3=keyOf('B','62001'), K4=keyOf('B','62002');
const at = time => `2026-06-30T${time}:00+07:00`;
const make = (company,document,time,amount,reference,run) => ({
  system:'S1',company,year:'2026',document,item:'10',ledger:'0L',
  postingDate:'2026-06-30',postedAt:at(time),currency:'VND',
  unit:'MILLION_VND',amount,reference,run
});
const source = [
  make('A','61001','16:20',120,'INV-A','L1'),
  make('A','61002','17:15',-120,'REV:61001/10','L2'),
  make('B','62001','17:40',75,'INV-B','L3'),
  make('B','62002','17:50',45,'INV-B2','L3')
];
// Expected payloads entered independently, not copied from a candidate.
const expected = [
  {system:'S1',company:'A',year:'2026',document:'61001',item:'10',ledger:'0L',postingDate:'2026-06-30',postedAt:'2026-06-30T16:20:00+07:00',currency:'VND',unit:'MILLION_VND',amount:120,reference:'INV-A',run:'L1'},
  {system:'S1',company:'A',year:'2026',document:'61002',item:'10',ledger:'0L',postingDate:'2026-06-30',postedAt:'2026-06-30T17:15:00+07:00',currency:'VND',unit:'MILLION_VND',amount:-120,reference:'REV:61001/10',run:'L2'},
  {system:'S1',company:'B',year:'2026',document:'62001',item:'10',ledger:'0L',postingDate:'2026-06-30',postedAt:'2026-06-30T17:40:00+07:00',currency:'VND',unit:'MILLION_VND',amount:75,reference:'INV-B',run:'L3'},
  {system:'S1',company:'B',year:'2026',document:'62002',item:'10',ledger:'0L',postingDate:'2026-06-30',postedAt:'2026-06-30T17:50:00+07:00',currency:'VND',unit:'MILLION_VND',amount:45,reference:'INV-B2',run:'L3'}
];
const grants = {'U-A':['A'],'U-B':['B'],'U-AB':['A','B'],'U-0':[]};
const expectedKeys = {'U-A':[K1,K2],'U-B':[K3,K4],'U-AB':[K1,K2,K3,K4],'U-0':[]};
const base = {
  contract:'DT06-M18',sourceSnapshot:'SYN_C18',policy:'LAB-P1',
  model:'LAB_AM_DT06',runtime:'LAB_R1',cut:'2026-06-30T18:00:00+07:00',
  period:'2026-06',ledger:'0L',unit:'MILLION_VND',currency:'VND',
  route:'APPROVED_LAB_CONSUMER',fullSource:true
};
const fields = ['system','company','year','document','item','ledger','postingDate',
  'postedAt','currency','unit','amount','reference','run'];
function validate(rows) {
  assert(Array.isArray(rows),'ROWS_NOT_ARRAY');
  const seen=new Set();
  for (const r of rows) {
    for (const f of fields) assert(r[f]!==undefined && r[f]!==null,'NULL_'+f);
    for (const f of ['system','company','year','document','item'])
      assert(typeof r[f]==='string' && r[f].length>0,'KEY_'+f);
    assert(r.system==='S1' && ['A','B'].includes(r.company),'SCOPE_NAMESPACE');
    assert(r.year==='2026' && r.ledger==='0L','SCOPE_LEDGER_YEAR');
    assert(r.postingDate==='2026-06-30','POSTING_DATE');
    assert(Number.isFinite(Date.parse(r.postedAt)) && r.postedAt.endsWith('+07:00'),'TIME');
    assert(Date.parse(r.postedAt)<=Date.parse(base.cut),'AFTER_CUT');
    assert(r.currency==='VND' && r.unit==='MILLION_VND','UNIT');
    assert(Number.isSafeInteger(r.amount),'AMOUNT');
    assert(!seen.has(key(r)),'DUPLICATE_KEY'); seen.add(key(r));
  }
}
function controls(rows) {
  validate(rows);
  return {
    rows:rows.length,
    sum:rows.length ? rows.reduce((s,r)=>s+r.amount,0) : null,
    positive:rows.filter(r=>r.amount>0).reduce((s,r)=>s+r.amount,0),
    negative:rows.filter(r=>r.amount<0).reduce((s,r)=>s+r.amount,0)
  };
}
function select(rows,user,selector=null,drillKey=null) {
  assert(Object.hasOwn(grants,user),'UNKNOWN_PERSONA');
  return rows.filter(r=>grants[user].includes(r.company))
    .filter(r=>selector===null || r.company===selector)
    .filter(r=>drillKey===null || key(r)===drillKey);
}
function expectedRows(user,selector=null,drillKey=null) {
  return expected.filter(r=>expectedKeys[user].includes(key(r)))
    .filter(r=>selector===null || r.company===selector)
    .filter(r=>drillKey===null || key(r)===drillKey);
}
function observation(rows,user,action,options={}) {
  const {selector=null,drillKey=null,exportAllowed=true}=options;
  const ctx={...base,user,action,selector,drillKey,exportAllowed};
  assert(['detail','total','drill','export'].includes(action),'UNKNOWN_ACTION');
  if(user==='U-0' || (action==='export' && !exportAllowed))
    return {ctx,state:'DENIED',rows:[],cell:null};
  const chosen=select(rows,user,selector,drillKey);
  const state=chosen.length ? 'COMPLETE' : 'EMPTY_ALLOWED';
  return {ctx,state,rows:action==='total'?[]:clone(chosen),
    cell:action==='total'?controls(chosen):null};
}
function compareRows(actual,exp) {
  validate(actual); validate(exp);
  const a=new Map(actual.map(r=>[key(r),r]));
  const e=new Map(exp.map(r=>[key(r),r]));
  const missing=[...e.keys()].filter(k=>!a.has(k));
  const extra=[...a.keys()].filter(k=>!e.has(k));
  const changed=[...e.keys()].filter(k=>a.has(k) &&
    fields.some(f=>a.get(k)[f]!==e.get(k)[f]));
  return {missing,extra,changed};
}
function verify(o,user,action,options={}) {
  const {selector=null,drillKey=null,exportAllowed=true}=options;
  const wantedContext={...base,user,action,selector,drillKey,exportAllowed};
  if(!same(o.ctx,wantedContext)) return 'UNKNOWN_CONTEXT';
  const denied=user==='U-0' || (action==='export' && !exportAllowed);
  if(denied)
    return o.state==='DENIED' && same(o.rows,[]) && o.cell===null
      ? 'PASS_EXPECTED_DENIAL' : 'FAIL_DENIAL';
  const exp=expectedRows(user,selector,drillKey);
  const state=exp.length ? 'COMPLETE' : 'EMPTY_ALLOWED';
  if(o.state!==state) return 'FAIL_RESPONSE_STATE';
  if(action==='total')
    return same(o.rows,[]) && same(o.cell,controls(exp)) ? 'PASS' : 'FAIL_TOTAL';
  if(o.cell!==null) return 'FAIL_UNEXPECTED_AGGREGATE';
  const d=compareRows(o.rows,exp);
  return d.missing.length+d.extra.length+d.changed.length===0 ? 'PASS' : 'FAIL_ROWS';
}
function mustThrow(fn,label) {
  let did=false; try { fn(); } catch { did=true; }
  assert(did,label);
}
// A deterministic replay model, NOT a SAP load/recovery implementation.
function replay(current,incoming) {
  validate(current); validate(incoming);
  const m=new Map(current.map(r=>[key(r),clone(r)]));
  for(const r of incoming) {
    if(m.has(key(r)))
      assert(fields.every(f=>m.get(key(r))[f]===r[f]),'SAME_KEY_DIFFERENT_PAYLOAD');
    else m.set(key(r),clone(r));
  }
  return [...m.values()];
}
validate(source); assert(same(source,expected),'INDEPENDENT_SOURCE_PARITY');
assert(same(controls(source),{rows:4,sum:120,positive:240,negative:-120}),'ALL_CONTROL');
assert(same(controls(expectedRows('U-A')),{rows:2,sum:0,positive:120,negative:-120}),'A_CONTROL');
assert(same(controls(expectedRows('U-B')),{rows:2,sum:120,positive:120,negative:0}),'B_CONTROL');
for(const u of ['U-A','U-B','U-AB','U-0'])
  for(const action of ['detail','total','drill','export']) {
    const o=observation(source,u,action);
    const result=verify(o,u,action);
    assert(result===(u==='U-0'?'PASS_EXPECTED_DENIAL':'PASS'),'MATRIX_'+u+action);
  }
const t0=source.slice(0,1), t2=source.slice(0,2);
assert(controls(t0).sum===controls(source).sum,'TOTAL_SAME_BEFORE_AFTER');
assert(verify(observation(t0,'U-AB','detail'),'U-AB','detail')==='FAIL_ROWS','T0_MISSING');
assert(verify(observation(t2,'U-AB','total'),'U-AB','total')==='FAIL_TOTAL','T2_NOT_RELEASE');
const beforeB=observation(t0,'U-B','total');
const finalA=observation(source,'U-A','total');
assert(beforeB.state==='EMPTY_ALLOWED' && beforeB.cell.rows===0 && beforeB.cell.sum===null,'B_EMPTY');
assert(finalA.state==='COMPLETE' && finalA.cell.rows===2 && finalA.cell.sum===0,'A_ZERO');
for(const [u,c] of [['U-A','B'],['U-B','A']]) {
  const options={selector:c};
  assert(verify(observation(source,u,'detail',options),u,'detail',options)==='PASS','FILTER_INTERSECTION');
}
const drill={drillKey:K2};
assert(verify(observation(source,'U-A','drill',drill),'U-A','drill',drill)==='PASS','DRILL_REVERSAL');
assert(observation(source,'U-A','drill',drill).rows[0].amount===-120,'DRILL_SIGN');
const otherDrill={drillKey:K3};
assert(verify(observation(source,'U-A','drill',otherDrill),'U-A','drill',otherDrill)==='PASS','NO_OTHER_COMPANY_DETAIL');
const noExport={exportAllowed:false};
assert(verify(observation(source,'U-A','export',noExport),'U-A','export',noExport)==='PASS_EXPECTED_DENIAL','EXPORT_BLOCKED');
const leaked=observation(source,'U-A','detail'); leaked.rows=clone(source);
assert(verify(leaked,'U-A','detail')==='FAIL_ROWS','N1_WRONG_SCOPE');
const swapped=observation(source,'U-B','detail'); swapped.rows=clone(source.slice(0,2));
assert(verify(swapped,'U-B','detail')==='FAIL_ROWS','N2_WRONG_COMPANY');
const forgedTotal=observation(source,'U-0','total');
forgedTotal.state='COMPLETE'; forgedTotal.cell={rows:4,sum:120,positive:240,negative:-120};
assert(verify(forgedTotal,'U-0','total')==='FAIL_DENIAL','N3_UNAUTHORIZED_TOTAL');
const missingReverse=observation(source,'U-A','detail'); missingReverse.rows.pop();
assert(verify(missingReverse,'U-A','detail')==='FAIL_ROWS','N4_MISSING_REVERSE');
const doubleSign=observation(source,'U-A','detail'); doubleSign.rows[1].amount=120;
assert(verify(doubleSign,'U-A','detail')==='FAIL_ROWS','N5_DOUBLE_SIGN');
const compensated=observation(source,'U-B','detail');
compensated.rows[0].amount=74; compensated.rows[1].amount=46;
assert(controls(compensated.rows).sum===120 && verify(compensated,'U-B','detail')==='FAIL_ROWS','N6_COMPENSATING');
const duplicate=observation(source,'U-AB','detail'); duplicate.rows.push(clone(duplicate.rows[0]));
mustThrow(()=>verify(duplicate,'U-AB','detail'),'N7_DUPLICATE');
const wrongCut=observation(source,'U-A','total'); wrongCut.ctx.cut='2026-06-30T17:00:00+07:00';
assert(verify(wrongCut,'U-A','total')==='UNKNOWN_CONTEXT','N8_CUT');
const wrongIdentity=observation(source,'U-A','total'); wrongIdentity.ctx.user='U-AB';
assert(verify(wrongIdentity,'U-A','total')==='UNKNOWN_CONTEXT','N9_IDENTITY');
const wrongPolicy=observation(source,'U-A','detail'); wrongPolicy.ctx.policy='LAB-P0';
assert(verify(wrongPolicy,'U-A','detail')==='UNKNOWN_CONTEXT','N10_POLICY');
const failed=observation(source,'U-B','detail'); failed.state='ERROR'; failed.rows=[];
assert(verify(failed,'U-B','detail')==='FAIL_RESPONSE_STATE','N11_ERROR_NOT_EMPTY');
const unit=observation(source,'U-B','detail'); unit.rows[0].unit='VND';
mustThrow(()=>verify(unit,'U-B','detail'),'N12_UNIT');
const nullKey=observation(source,'U-B','detail'); nullKey.rows[0].document=null;
mustThrow(()=>verify(nullKey,'U-B','detail'),'N13_NULL_KEY');
const changedReference=observation(source,'U-A','detail'); changedReference.rows[1].reference='INV-A';
assert(verify(changedReference,'U-A','detail')==='FAIL_ROWS','N14_REFERENCE');
const exportLeak=observation(source,'U-A','export'); exportLeak.rows.push(clone(source[2]));
assert(verify(exportLeak,'U-A','export')==='FAIL_ROWS','N15_EXPORT_SCOPE');
const oldResult=observation(source,'U-A','total'); oldResult.ctx.fullSource=false;
assert(verify(oldResult,'U-A','total')==='UNKNOWN_CONTEXT','N16_UNCERTIFIED_SOURCE');
const restored=replay(t0,source.slice(1));
assert(same(controls(restored),{rows:4,sum:120,positive:240,negative:-120}),'RESTORED');
assert(same(replay(restored,source),restored),'REPLAY_FIXED_SNAPSHOT');
const conflict=clone(source); conflict[0].amount=121;
mustThrow(()=>replay(restored,conflict),'REPLAY_CONFLICT');
const reordered=clone(source).reverse();
assert(verify(observation(reordered,'U-AB','detail'),'U-AB','detail')==='PASS','ORDER_INDEPENDENT');
console.log('ALL_SYNTHETIC_COMPANY_ACCESS_ASSERTIONS_PASSED');
console.log('T0 rows=1 net=120; T2 rows=2 net=0; T3 rows=4 net=120');
console.log('U-A rows=2 net=0; U-B rows=2 net=120; U-AB rows=4 net=120; U-0 DENIED');
```

### 5.2 Đọc kết quả mà không suy quá mức

Khi mọi assertion đạt, ba dòng in cuối phải đúng như trên. Điều được chứng minh là các hằng, bộ chọn và bộ so trong lab nhất quán với những ca đã nêu. Không có bất kỳ bằng chứng nào về xác thực SAP, row-level enforcement thực tế, kết nối SAC, phiên bản deploy, chính sách export hoặc lịch replication của một tenant.

Một số điểm cố ý giữ chặt:

- Expected của U-A/U-B được nêu bằng **tập khóa**, không chỉ tổng và không lấy từ chính response đang kiểm.
- So sánh không phụ thuộc thứ tự dòng. Hai response cùng các dòng nhưng sắp xếp khác vẫn có thể tương đương.
- Khóa NULL, trùng khóa và đơn vị sai là lỗi cấu trúc bị chặn. Không dùng `DISTINCT` hoặc biến NULL thành chuỗi để làm bài qua kiểm.
- Payload gồm ledger, posting date, dấu tiền, currency, đơn vị, reference và lượt. Một quyền đúng theo company không sửa được payload sai.
- `fullSource=true` trong context chỉ là một điều kiện được yêu cầu; người có trách nhiệm vẫn phải kiểm chứng nó bằng nguồn/nhật ký. Oracle không tự xác thực nhãn manifest hay certificate.
- Nhãn route không mô phỏng toàn bộ SAC/OData/SQL. Mỗi đường tiêu thụ thật cần kế hoạch kiểm riêng đúng capability, identity và audience.

Trong mô hình phục hồi, `replay` gộp cùng khóa/cùng payload và chặn cùng khóa/khác payload. Đây không phải lệnh nạp hoặc thuật toán recovery SAP. Nó chưa mô phỏng commit, mất điện, checkpoint, retention, thứ tự thay đổi mới hoặc xóa. Không được dùng một lần replay ổn định của bốn record để tuyên bố exactly-once cho pipeline thật.

### 5.3 Ma trận ca âm và giá trị của từng phép kiểm

| Ca độc lập | Sai lệch của candidate | Vì sao tổng/count có thể gây hiểu nhầm | Cổng bắt lỗi |
|---|---|---|---|
| N1 | U-A nhận cả A và B | Tổng toàn tập vẫn là 120 đúng nguồn | Scope/tập khóa cho U-A |
| N2 | U-B nhận hai dòng A | Count vẫn 2, nhưng net 0 thay 120 | Company/key/payload |
| N3 | U-0 nhận ô tổng 120 | Không có chi tiết vẫn có thể lộ số tổng | Expected denial, không chỉ số dòng chi tiết |
| N4 | U-A thiếu R2 | Giao diện còn một dòng hợp lệ | Completeness theo khóa, dấu đảo |
| N5 | R2 bị đổi thành +120 | Count vẫn 2 và mọi khóa đều có | So payload, cổng số có dấu |
| N6 | R3=74, R4=46 | Count 2/net 120 đều đúng | Từng payload, không chỉ SUM |
| N7 | Lặp R1 | Có thể giấu bằng DISTINCT ở tầng trình bày | Unique key trước so |
| N8–N10 | Sai cut, identity hoặc policy | Giá trị vẫn có thể khớp ngẫu nhiên | Context phải cùng hợp đồng |
| N11 | Request lỗi bị trình bày như rỗng | Màn hình không có dòng | Response state, không nhận lỗi là deny đúng |
| N12–N13 | Sai đơn vị hoặc key NULL | Chuỗi số có vẻ quen thuộc | Schema/đơn vị/khóa |
| N14 | R2 sai reference | Tổng và khóa không đổi | Payload provenance |
| N15 | Export U-A có thêm R3 | Màn hình U-A có thể vẫn đúng | Kênh export có cổng scope riêng |
| N16 | Nguồn chưa chứng nhận đủ | Dữ liệu A vẫn có thể đúng | Nguồn/cut/manifest chưa được xác minh |

Các lỗi được thử độc lập; không cộng N1 rồi N6 vào cùng response và dùng một kết luận chung. Sửa một lỗi không chứng minh lỗi khác tự hết. Tương tự, các thao tác total/detail/drill/export là những nghĩa phản hồi khác nhau; không chép payload của chi tiết sang total rồi gọi là cùng kênh.

## 6. Sản phẩm mẫu: hồ sơ đầu-cuối cho DT-06

### 6.1 Chuỗi quyết định không bỏ qua T2

Đầu vào của nhóm phân tích là hợp đồng DT-06 và bốn dòng nguồn. Nhóm phát triển bàn giao khóa năm trường, công thức signed amount và reference đảo. Nhóm vận hành bàn giao nhật ký L1/L2/L3, phiên bản quy tắc và ảnh đích để đối chiếu. Chủ nghiệp vụ duyệt tổng theo A/B và persona; người kiểm lưu kết quả chỉ trong audience được phép.

Tại T0, nhóm thấy U-AB có net 120. So độc lập từng company cho ra A chênh +120/B chênh −120, và thiếu R2/R3/R4. Kết luận là **HOLD dữ liệu mốc 18:00**. Chưa có chứng cứ để quy mọi khác biệt thành lỗi DAC.

Sau khi có phương án phục hồi được nguồn hỗ trợ và phê duyệt riêng, mô hình T2 đưa R2 vào. A có hai dòng/net 0 nhưng B vẫn rỗng, U-AB net 0. T2 phải giữ HOLD toàn sản phẩm. Không loại lại R2 để làm tổng về 120, không cập nhật mốc hoàn tất chỉ vì lượt L2 đã xong.

Mô hình T3 nhận R3/R4: bốn khóa riêng biệt, positive 240, negative −120, net 120. Chạy lại cùng phạm vi cố định không thêm dòng. Lúc đó đối chiếu bốn persona trên đúng cùng ảnh: U-A hai dòng/net 0; U-B hai dòng/net 120; U-AB bốn dòng/net 120; U-0 không được cấp dữ liệu. Mọi đường drill/filter/export bắt buộc còn cần kết quả riêng, không suy từ một ảnh tổng.

### 6.2 Các quyết định thiết kế và lý do

| Quyết định | Vì sao cần | Rủi ro bị chặn |
|---|---|---|
| Viết expected từ nguồn và quyền đã duyệt, trước khi đọc candidate | Kết quả của hai client có thể cùng sai | Hai total 120 hoặc hai response thiếu đảo cùng được tin là đúng |
| Giữ Company/System trong khóa và trong scope | Hai giao dịch có thể trùng số hoặc tổng | Gộp namespace, A/B lẫn nhau |
| Kiểm count, key, payload, positive/negative và net | Một đại lượng không bao trùm tất cả lỗi | Lặp bù khóa thiếu, đảo dấu, payload bù SUM |
| Giữ T0/T2/T3 và lịch sử kết luận | Phục hồi một phần có thể làm tổng tạm thời “xấu hơn” | Công bố T2 hoặc sửa chuẩn để giữ net 120 |
| Tách principal/policy/route khỏi layout | Cùng story không bảo đảm cùng identity hiệu lực | Dùng filter hay account quản trị thay bằng chứng quyền |
| Kiểm export/drill riêng với audience riêng | Kênh khác có thể trả scope hoặc grain khác | Màn hình đúng nhưng payload chi tiết/xuất sai |

Một nhánh ngoại lệ quan trọng: không có bằng chứng L3 đã nạp đủ thì U-B rỗng không được ký là “DAC chặn đúng”. Một nhánh khác: U-0 không nhận dữ liệu vì timeout cũng không được ký là “deny đúng”. Cả hai cần owner xử lý đúng lớp vấn đề; không nới quyền hoặc sửa số liệu để làm buổi thử tiếp tục.

### 6.3 Biên bản mẫu có giới hạn bằng chứng

```text
Evidence: LAB_DT06_COMPANY_ACCESS_T3
Scope: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Contract: DT-06; system S1; ledger 0L; fiscal year 2026; posting period 06/2026
Cut: 2026-06-30T18:00:00+07:00
Source: four approved synthetic rows R1..R4
Unit: MILLION_VND; signed amount already includes reversal sign
Identity labels: U-A / U-B / U-AB / U-0 (not real accounts)
Policy: LAB-P1; U-A={A}; U-B={B}; U-AB={A,B}; U-0=no data entitlement

Source/target at T3: 4 rows / 4 distinct five-part keys
Positive=240; negative=-120; net=120
A: rows=2; keys=R1,R2; net=0
B: rows=2; keys=R3,R4; net=120
Missing/extra/duplicate/wrong payload: 0 / 0 / 0 / 0
Replay of same fixed snapshot: unchanged 4 rows and per-company balances

User observations in fixture:
U-A: detail/drill/export in approved scope; total rows=2/net=0
U-B: detail/drill/export in approved scope; total rows=2/net=120
U-AB: detail rows=4; total rows=4/net=120
U-0: expected policy denial; no detail rows or aggregate cell supplied
Other-company selector: no permission expansion
Export-blocked variant: no payload supplied

Fixture data and modeled response contract: PASS for cases explicitly listed
T0 conclusion: remains HOLD at source cut 18:00
T2 conclusion: remains HOLD for full product
SAP runtime, effective identity, deployed DAC/model, actual connection,
actual drill/export, real refresh/cache behavior: NOT EXECUTED / NOT VERIFIED
Operational release: HOLD until authorized owners provide required evidence
```

Không ghi thời gian truy vấn SAP giả vào biên bản. Trong kiểm chứng thật, các số đo thời gian phải được quan sát đúng query/connection và phân biệt timeout với query hoàn tất. Mã oracle chạy nhanh không cho biết độ trễ mạng hay hiệu năng model.

Nếu cần hai gói bằng chứng riêng, U-A chỉ nhận phần A và kết luận tương ứng; U-B chỉ phần B. Người có quyền đối soát tổng hợp được xem gói U-AB theo phạm vi được duyệt. Chia nhỏ audience không làm mất hồ sơ gốc; người điều phối có thể lưu tham chiếu tới bản hạn chế thay vì sao chép dữ liệu vượt quyền vào chat/email.

### 6.4 Tiêu chí nghiệm thu khép kín cho bộ sản phẩm mẫu

Đầu ra của case không chỉ là ô net 120: đó là expected theo persona, ma trận kênh ở mục 4.2, oracle và các biên bản có lịch sử T0/T2/T3. Sáu tiêu chí sau dùng cùng dữ kiện nguồn và đơn vị triệu VND; chúng chốt kết luận cho fixture, không tự cấp quyền triển khai hay ký nghiệm thu một tenant.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận bắt buộc |
|---|---|---|
| Nguồn đủ bốn dòng tại 18:00, T0 chỉ có R1 | So từng company và tập khóa thay vì chỉ net | A chênh +120, B chênh −120, thiếu R2/R3/R4; HOLD dữ liệu dù net toàn bộ vẫn 120 |
| T2 đã có R1/R2, chưa có L3 | Đối chiếu chuẩn đầy đủ theo A/B | A hai dòng/net 0 nhưng B vẫn thiếu R3/R4; toàn sản phẩm HOLD, không công bố từ kết quả riêng A |
| T3 có bốn khóa và payload đúng | So nguồn, count, positive/negative, rồi nhận lại cùng ảnh | Bốn dòng; positive 240/negative −120/net 120; replay không thêm dòng hay đổi số dư từng company; PASS dữ liệu fixture |
| Cùng T3 và policy LAB-P1, U-B/U-AB đều có net 120 | So expected từng persona và từng kênh được phép | U-B chỉ R3/R4, U-AB R1–R4; không chấp nhận R1/R2 trong response U-B dù total không đổi |
| U-0 hoặc biến thể export bị chặn theo hợp đồng | Kiểm response state, rows và cell riêng | Không cấp payload/ô tổng; request lỗi không được coi là expected denial đã kiểm thành công |
| Oracle và các ca mẫu đạt nhưng chưa có identity/runtime/connection thực tế | Đánh giá hồ sơ bàn giao và audience của bằng chứng | Chỉ PASS phần fixture đã nêu; SAP runtime UNKNOWN/NOT EXECUTED và phát hành vận hành HOLD tới khi owner cung cấp bằng chứng |

Nhánh ngoại lệ ở hàng cuối không được giải bằng cách mượn account rộng quyền, tự deploy hoặc sao chép gói U-AB cho U-A. Người điều phối giữ danh sách phần còn thiếu và tham chiếu hạn chế tới bằng chứng, thay vì biến quyền đọc phục vụ kiểm thử thành quyền công bố.

## 7. Kế hoạch áp dụng được bàn giao, không thực hiện trong bài

### 7.1 Trước phiên kiểm đã được phê duyệt

Chủ dữ liệu xác nhận công thức doanh thu, nguồn hợp lệ, cutoff, bốn khóa và bảng đối chiếu A/B. Chủ quyền xác nhận persona, định danh hiệu lực và scope công ty. Chủ mô hình xác nhận technical ID/model runtime, DAC/mapping và các phụ thuộc có liên quan. Chủ vận hành xác nhận trạng thái nạp, rule version, các lượt thiếu và điều kiện công bố lại.

Người kiểm thống nhất phạm vi quan sát, không được tự đề nghị thêm quyền rộng để thuận tiện. Account của hai công ty phải là account thử được chủ sở hữu cho phép dùng; người dùng không gửi mật khẩu, cookie, token hay dữ liệu cá nhân vào bài. Nếu thiếu account được ủy quyền, có thể hoàn thiện expected và biên bản lab trước, đánh dấu runtime còn chờ.

Trong kế hoạch, chỉ định một người điều phối để tránh so kết quả vừa thay policy vừa nạp bù mà không biết thay đổi nào tạo ra khác biệt. Nếu không thể giữ snapshot, cần cơ chế tương đương có bằng chứng hoặc kết luận giới hạn; hai lần đọc “gần nhau” không tự trở thành cùng ảnh.

### 7.2 Trong từng lần quan sát đã được phép

Mỗi persona cần cùng bộ điều kiện nghiệp vụ nhưng không cùng tập quyền. Người được phép đọc kiểm tra đúng connection, model, biến và filter, rồi lưu kết quả tối thiểu cần thiết. Không ghi tên hiển thị làm bằng chứng principal nếu chưa xác nhận mapping identity. Không biến một ảnh preview của admin thành kết quả U-A.

Kiểm total ở company grain và ở tổng hợp được giao; sau đó kiểm chi tiết/truy ngược ở grain được hỗ trợ. Sự hiện diện của hai dòng bù trừ là bằng chứng quan trọng cho U-A. Phần truy vết cần nối được từ báo cáo tới bộ lọc, model, nguồn CDS được phép dùng, khóa chứng từ và nhật ký nạp, nhưng chỉ trong phạm vi quyền của người thực hiện.

Nếu gặp kết quả bất ngờ có khả năng chứa dữ liệu ngoài phạm vi, dừng phổ biến, giữ bằng chứng tối thiểu trong nơi hạn chế đã duyệt và báo owner. Không mở rộng truy vấn để xem còn lộ gì. Một ca âm trên bộ fixture không cho phép dò dữ liệu thật.

### 7.3 Sau khi thay đổi hoặc phục hồi

Giữ nguyên biên bản T0; tạo biên bản mới cho ảnh sau sửa và liên kết tới rule/lượt thay đổi. Không ghi đè HOLD cũ bằng PASS mới. Nạp bù đủ ba dòng thiếu trong tình huống không có nghĩa mọi lịch tương lai đã đúng; chủ vận hành cần kiểm lịch kế tiếp trong một công việc được phê duyệt riêng.

Nếu policy thu hồi hoặc đổi audience, đánh giá lại cache/kết quả cũ/tệp đã xuất theo chính sách tổ chức. Không tự kết luận client đã xóa bản cũ chỉ vì phiên mới trả ít dòng hơn. Không tuyên bố mọi client hỗ trợ cùng hành vi export hoặc refresh nếu chưa xác minh theo tài liệu và phiên bản.

### 7.4 Những gì không được dùng làm đường tắt nghiệm thu

- “Admin thấy đủ bốn dòng” không thay U-A/U-B đọc đúng scope.
- “U-A thấy 0” không thay xác minh có hai dòng bù trừ hay chỉ có tập rỗng.
- “Hai tài khoản đều thấy 120” không thay chứng minh mỗi tài khoản nhận đúng keys.
- “Bảng quyền đã sửa” không thay xác minh policy và runtime có hiệu lực.
- “Refresh xong” không thay nguồn đã đủ L1–L3 ở cutoff.
- “Không export được” không tự chứng minh đang bảo vệ đúng; có thể là lỗi client hoặc action không được hỗ trợ.
- “Chỉ gửi ảnh, không gửi CSV” không làm dữ liệu ngoài quyền trở thành được phép chia sẻ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả trong DT-06 | Cách sửa có bằng chứng |
|---|---|---|
| Chỉ so tổng toàn bộ 120 | T0 và T3 bị xem là như nhau | So A/B, bốn khóa, positive/negative và trạng thái từng lượt |
| Dùng tài khoản quản trị để ký hai company | Không kiểm đường quyền của người dùng thật | Lập persona/test account được duyệt, quan sát đúng principal/consumer |
| Lấy filter A làm cơ chế quyền | Có thể chỉ che B ở layout | Đối chiếu scope policy riêng, filter chỉ giao với tập quyền |
| Xóa dòng hóa đơn gốc khi gặp đảo | A thành −120 | Giữ cả R1/R2 theo công thức nguồn đã chốt |
| Đổi dấu R2 thêm lần nữa | A thành +240 | So payload signed amount với nguồn và oracle độc lập |
| Coi B rỗng ở T0 là đã chặn đúng | B chưa được nạp, không phải bằng chứng ACL | Tách source completeness, response state và access scope |
| Coi A net 0 là không có giao dịch | Mất khả năng chứng minh đảo và truy ngược | Giữ count 2/tập khóa R1/R2 cùng tổng 0 |
| Cộng kết quả U-A và U-AB như hai phần rời nhau | A bị đếm lại, đặc biệt sai ở positive/negative | Không cộng các audience giao nhau; tổng nghiệp vụ tính từ tập khóa nguồn |
| Dùng hai client cùng kết quả làm oracle | Cả hai có thể đọc cùng ảnh thiếu hoặc cùng model sai | Expected độc lập theo nguồn, quyền và cutoff |
| Gộp lỗi truy vấn vào kết quả rỗng | Timeout của U-0 được nhận là deny thành công | Lưu response/error và phân biệt chưa quan sát với không cấp dữ liệu |
| Chỉ kiểm tổng, bỏ drill/export | Kênh chi tiết có thể không khớp scope/grain | Kiểm từng kênh được duyệt; kênh bị chặn phải không cấp payload |
| Chia sẻ gói U-AB cho U-A | Bằng chứng kiểm quyền lại làm lộ dữ liệu B | Phân audience bằng chứng, chia sẻ tham chiếu hạn chế khi thích hợp |
| Công bố sau T2 | A đủ nhưng B vẫn thiếu, tổng toàn bộ 0 | Giữ HOLD đến khi L3 và mọi cổng đã được kiểm |
| Dùng manifest đúng nhãn để thay đối chiếu | Nhãn có thể bị chép từ lần khác | Nối runtime/policy/cut với readback và nguồn bằng chứng thực tế |

## Bài thực hành

Các bài độc lập. Không cộng thay đổi của một bài vào bài khác nếu đề không nói rõ. Không cần tài khoản SAP, không nhập thông tin đăng nhập và không tạo tệp xuất thật.

### Bài 1. Phân biệt một số 0 và một tập rỗng

**Đầu vào:** U-B đọc T0; U-A đọc T3; U-0 được đưa một ô tổng 0. Quyền theo bảng mục 3.3.

**Đầu ra cần nộp:** Ba kết luận riêng, gồm count nghiệp vụ kỳ vọng, tập khóa, tổng hoặc trạng thái không được cấp dữ liệu. Chỉ ra vì sao không được ký chung “cả ba đều không có doanh thu”. Tách hành vi trên T0 khỏi yêu cầu đầy đủ ở mốc 18:00.

### Bài 2. Tổng giống nhau nhưng key khác nhau

**Đầu vào:** Ở T3, U-B và U-AB đều báo net 120. Candidate X cho U-B có R3/R4. Candidate Y cho U-B có cả R1–R4. Candidate Z cho U-A có R3/R4.

**Đầu ra cần nộp:** Count, net, positive/negative và danh sách key ngoài scope hoặc thiếu của từng candidate. Nêu ít nhất một phép kiểm không dựa vào tổng. Không kết luận quyền chỉ từ count.

### Bài 3. Phục hồi một phần rồi chạy lại

**Đầu vào:** T0 chỉ có R1. Bước thứ nhất bổ sung R2. Bước thứ hai bổ sung R3/R4. Bước thứ ba nhận lại toàn bộ R1–R4 theo quy tắc `replay` lab, không append.

**Đầu ra cần nộp:** Count và net toàn bộ/A/B sau từng bước; trạng thái cổng phát hành. Giải thích vì sao net đổi 120→0→120 là diễn biến đúng của phục hồi nhưng T2 vẫn HOLD. Tính kết quả nếu bước thứ ba append cả bốn dòng thay vì nhận lại ổn định.

### Bài 4. Màn hình đúng, export hoặc drill sai

**Đầu vào:** U-A ở T3 có total count 2/net 0. Candidate export được cho phép chứa R1/R2/R3; candidate drill R2 lại hiển thị amount +120. Đây là hai ca độc lập. Ca thứ ba export bị policy chặn nhưng client vẫn cung cấp một ô net 0.

**Đầu ra cần nộp:** Đánh giá từng kênh, key/payload sai và quyết định giữ cổng. Nêu cách lưu bằng chứng tối thiểu đúng audience, không thực hiện xuất hay mở thêm dữ liệu.

### Bài 5. Cùng số nhưng không cùng ngữ cảnh

**Đầu vào:** Hai ảnh đều có total 120. Phiếu A ghi U-AB/cut 18:00/LAB-P1/runtime R1; phiếu B chỉ có tên story, chưa biết identity, cutoff hoặc policy. Một người đề nghị dùng B thay cho kết quả U-B vì tổng đúng.

**Đầu ra cần nộp:** Các thông tin còn thiếu, kết luận PASS/HOLD/UNKNOWN phù hợp và ba lớp bằng chứng cần bổ sung. Nêu vì sao thêm Company vào axes không tự giải quyết thiếu identity.

### Bài 6. Thiết kế thêm một ca âm không đổi net

**Đầu vào:** Copy riêng response U-B T3 rồi đổi R3 từ 75 thành 74, R4 từ 45 thành 46. Giữ cùng keys/context/currency. Không sửa expected.

**Đầu ra cần nộp:** Tính count, net, positive, negative; số key thiếu/thừa và số payload sai. Viết tiêu chí nghiệm thu bằng một câu rõ, kèm giới hạn rằng phép thử mô phỏng không chứng nhận quyền trên SAP thật.

<details>
<summary>Gợi ý tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** U-B trên T0: tập hiện có theo scope B rỗng, count 0, oracle dùng sum null; tuy nhiên chuẩn mốc 18:00 đòi R3/R4/count 2/net 120 nên chưa đủ dữ liệu. U-A trên T3: R1/R2, count 2, net 0, positive 120/negative −120; không phải rỗng. U-0: hợp đồng không cấp chi tiết hoặc tổng; một ô tổng 0 vẫn không phải bằng chứng deny đúng vì nó cung cấp dữ liệu ngoài loại response đã chốt. Không suy HTTP status của SAP từ nhãn DENIED lab.

**Bài 2.** X: count 2, net 120, positive 120/negative 0; đúng R3/R4. Y: count 4, net 120, positive 240/negative −120; extra/outside U-B là R1/R2; HOLD scope. Z: count 2, net 120, positive 120/negative 0; so U-A thì thiếu R1/R2 và thừa R3/R4; HOLD. Key/company, multiplicity và payload là các phép kiểm trực tiếp; count 2 không đủ cho Z.

**Bài 3.** Sau bổ sung R2: toàn bộ count 2/net 0, A 2/0, B 0/rỗng; toàn sản phẩm HOLD. Sau R3/R4: toàn bộ 4/120, A 2/0, B 2/120; mô hình dữ liệu đạt chuẩn, runtime và quyền thật vẫn chưa kiểm. Replay đúng giữ nguyên các số. Append cả bốn làm count 8/net 240, A 4/net 0 và B 4/net 240; A vẫn có net 0 nhưng trùng hai key. Sau append, positive 480/negative −240; không được dùng DISTINCT ở báo cáo để che lỗi nạp.

**Bài 4.** Total đúng không cứu kênh khác. Export có thêm R3 của B, count 3/net 75 nên sai scope; chỉ lưu bằng chứng tối thiểu trong nơi người có thẩm quyền được xem. Drill R2 đổi −120 thành +120 nên payload sai dù key đúng. Export bị chặn phải không có payload; ô net 0 không đáp ứng hợp đồng deny của lab. Không kiểm bằng cách thực hiện export thật hoặc mở rộng truy vấn ngoài phạm vi.

**Bài 5.** Thiếu principal hiệu lực, policy/runtime, cutoff nguồn, query/filter/variable, trạng thái hoàn tất và coverage của B. Kết luận equality/context của B là UNKNOWN, release HOLD; chưa được gọi B là bằng chứng U-B. Cần (1) identity và quyền được owner duyệt, (2) model/DAC/runtime/connection có hiệu lực, (3) source/readback cùng cutoff và grain. Axes chỉ đổi layout, không xác thực người gửi truy vấn.

**Bài 6.** Count 2/net 120/positive 120/negative 0 đều giữ nguyên. Missing 0, extra 0, changed payload 2. Tiêu chí: với DT-06/P1/T3 và U-B cùng manifest, phép đọc phải trả đúng hai key cùng amount 75 và 45, không chỉ net 120; khác một payload giữ HOLD. Oracle chỉ chứng minh candidate tổng hợp bị bắt, không chứng minh DAC hoặc client thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Tôi đang chứng nhận bộ chọn quyền trên một ảnh đích, hay đầy đủ dữ liệu tại cutoff nguồn 18:00? Hai câu hỏi có cùng expected không?
2. Tôi có thể nêu bốn key và hai tổng theo company mà không nhìn kết quả admin không?
3. Một người thấy 0 là rỗng, bù trừ, bị từ chối, suppression hay request lỗi? Bằng chứng nào phân biệt?
4. Principal của consumer, policy version và model runtime có được xác minh hay chỉ là tên trên ảnh chụp?
5. Detail, total, drill, filter và export có cùng scope được phép không? Kênh không hỗ trợ đã được ghi rõ thay vì tự thay bằng kênh khác chưa?
6. Biên bản có giữ HOLD của T0/T2, lịch L1–L3, phép thử replay và điều kiện kiểm lần tiếp theo không?
7. Gói bằng chứng gửi cho từng người có vô tình chứa công ty họ không được xem không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Không cùng expected. Kiểm bộ chọn trên T0 có thể thấy U-B rỗng đúng với ảnh đích đó, nhưng chuẩn đầy đủ tại 18:00 vẫn yêu cầu hai dòng B. Vì vậy cần ghi rõ scope T0 và giữ HOLD dữ liệu mốc nguồn, không đổi chuẩn C18 để làm kết quả đạt.

**Câu 2.** Khóa là S1/A/2026/61001/10, S1/A/2026/61002/10, S1/B/2026/62001/10 và S1/B/2026/62002/10. A có +120−120=0, B có 75+45=120 triệu VND; các số này suy từ nguồn và công thức đã chốt, không cần lấy response admin làm oracle.

**Câu 3.** Cần state hoàn tất/lỗi, count, key/payload và ngữ cảnh layout. U-B/T0 rỗng nhưng nguồn thiếu; U-A/T3 có hai key bù trừ; U-0 không được cấp dữ liệu; suppression có thể ẩn nhóm 0; request lỗi thì chưa có readback hợp lệ. Một ký tự 0 trên màn hình không phân biệt năm trường hợp.

**Câu 4.** Tên người hoặc story chưa đủ. Phải có bằng chứng đúng principal hiệu lực của connection, policy/mapping và bản runtime phục vụ lần quan sát; nếu chỉ có nhãn manifest thì context còn UNKNOWN. Không dùng người đang đăng nhập trình duyệt hay Save draft để điền phần chưa xác minh.

**Câu 5.** Scope phải thỏa cùng hợp đồng quyền, nhưng mỗi action có grain và điều kiện riêng. Total cần ô tổng đúng tập đóng góp; detail/drill cần đúng key và payload; filter chỉ thu hẹp quyền; export chỉ có payload khi action đó được cho phép. Kênh không hỗ trợ ghi NOT TESTED/ngoài phạm vi, không đổi đối tượng hay mở đường khác để thay bằng chứng.

**Câu 6.** Giữ kết luận T0 thiếu ba dòng và T2 còn thiếu B; T3 là hồ sơ mới có liên kết tới L2/L3 và rule đã sửa. Replay cùng ảnh phải giữ bốn dòng và từng số dư, không chứng minh lịch tương lai hay exactly-once. Kiểm lịch kế tiếp cần bằng chứng riêng dưới phạm vi phê duyệt, không tự đánh dấu hoàn tất từ oracle.

**Câu 7.** Đối chiếu audience của người nhận với dữ liệu họ có thể thấy trong mọi trang/ảnh/payload bằng chứng. Gói A chỉ chứa A, gói B chỉ B; bản tổng hợp bốn dòng dành cho người có scope A+B. Nếu cần dẫn kết luận chung, dùng tham chiếu hạn chế được phép thay vì chép dữ liệu B vào gói A.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng DT-06 giữ source S1/ledger 0L/năm 2026/tháng 06, cut 18:00 +07 và đơn vị triệu VND; không trộn ca kỳ nghiệm thu dịch vụ.
- [ ] Bốn key giữ đủ System/Company/FiscalYear/Document/Item dạng chuỗi; sổ và kỳ vẫn được kiểm như phạm vi bắt buộc.
- [ ] Công thức giữ cả R1/R2 theo dấu có sẵn; A net 0, B net 120, toàn bộ positive 240/negative −120/net 120.
- [ ] Expected của từng persona được dựng từ nguồn và quyền duyệt, không sao response candidate hoặc account quản trị.
- [ ] T0/T2/T3 có count/tập khóa và kết luận riêng; T0 tổng 120 và T2 A đủ không làm sản phẩm đầy đủ ở cut 18:00.
- [ ] U-A chỉ R1/R2, U-B chỉ R3/R4, U-AB đủ bốn; U-0 không được cung cấp chi tiết hay ô tổng theo hợp đồng lab.
- [ ] Phân biệt U-B/T0 allowed-empty, U-A/T3 hai dòng ròng 0, expected denial, suppression và request lỗi bằng state cùng readback.
- [ ] Principal/policy/model runtime/connection, cut và query cùng lần quan sát được liên kết; nhãn manifest chưa xác minh không được coi là bằng chứng.
- [ ] Total/detail/drill/filter/export được xét đúng capability và quyền action; filter không mở scope, export bị chặn không có payload.
- [ ] So key/payload/multiplicity, dấu/reference/đơn vị cùng positive/negative/net; các ca N1–N16 và replay được kiểm độc lập.
- [ ] Gói bằng chứng chỉ tới audience được duyệt, không chứa mật khẩu/token hay dữ liệu công ty ngoài quyền; thấy sai scope thì dừng phổ biến và báo owner.
- [ ] Biên bản tách PASS fixture khỏi SAP runtime/consumer chưa kiểm và phát hành HOLD; không tuyên bố đã nạp bù, deploy, đăng nhập hay xuất tệp thật.

## Ghi nhớ

Điểm cốt lõi cần giữ: **thử hai công ty là thử đúng danh tính, đúng tập chứng từ và đúng đường tiêu thụ**, không phải đăng nhập hai lần rồi so một ô tổng. DT-06 chỉ hoàn tất ở lớp fixture khi dữ liệu và quyền mô hình hóa cùng đúng. Công bố trên hệ thống thật còn cần bằng chứng được thu thập trong phạm vi được phê duyệt, tại đúng runtime và dưới đúng persona.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây đã được mở và đối chiếu ngày **17/12/2026**. Tên nút, khả năng hỗ trợ, loại space, vai trò và đường tiêu thụ có thể thay đổi theo phiên bản; kiểm tài liệu đúng môi trường trước khi người có thẩm quyền áp dụng. Fixture DT-06, persona, nhãn decision, schema evidence và thuật toán JavaScript là dữ liệu/thiết kế học tập, không phải cơ chế bảo mật được SAP chứng nhận.

1. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): permissions entity, tiêu chí dòng, loại space và ranh giới tiêu thụ.
2. [Create a “Single Values” Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md): dạng identifier và trường hợp không có permission ID tương ứng.
3. [Apply a Data Access Control to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/apply-a-data-access-control-to-an-analytic-model-8d8e2f9.md): DAC trực tiếp/thông qua nguồn/dimension và mapping criteria.
4. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): data viewer, giới hạn preview và phạm vi View as User.
5. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): analytic preview, filter/variable, totals, zero suppression và bảo vệ export.
6. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): tách định nghĩa design-time với bản runtime dùng để kiểm.
7. [Modeling Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/modeling-data-5c1e3d4.md): phân biệt analytic model và view, chọn đường tiêu thụ phù hợp thay vì đổi đối tượng giữa phiên nghiệm thu.
