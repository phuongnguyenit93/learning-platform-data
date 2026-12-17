# Kiểm tra người dùng không có bản ghi cấp quyền

> **Trọng tâm bài học:** Không có bản ghi cấp quyền, có quyền nhưng đích chưa có dòng và có hai dòng bù trừ ròng 0 cần ba kết luận khác nhau. **Nguyên tắc cốt lõi:** Chốt identity, policy và ảnh dữ liệu rồi kiểm từng bề mặt theo expected độc lập; màn hình trống hoặc một tổng đúng không thay bằng chứng quyền và độ đầy đủ.

## Mục tiêu học tập

- Phân biệt no-grant, allowed-empty, net-zero và quan sát lỗi bằng dữ kiện của đúng persona.
- Thiết kế expected độc lập theo full key, payload và sáu bề mặt mô phỏng, không lấy kết quả quản trị làm chuẩn thay người xem.
- Tính số dòng, khóa thiếu và tổng có dấu DT-06 ở PRE, L2_ONLY và COMPLETE theo đúng đơn vị triệu VND.
- Kiểm chứng lỗi lộ scalar hoặc company dù chi tiết trống hay grand total không đổi.
- Xử lý identity/policy/coverage chưa đủ bằng UNKNOWN và giao đúng owner, không thay tiền điều kiện bằng thao tác mở quyền.
- Lập phiếu tách PASS fixture, cổng chất lượng và bằng chứng runtime/consumer chưa được kiểm.

Một người dùng mở được báo cáo nhưng không thấy dòng nào. Có ít nhất ba cách giải thích rất khác nhau: người đó không được cấp quyền trên dữ liệu, người đó có quyền nhưng dữ liệu chưa được nạp, hoặc các dòng được phép có tổng ròng bằng 0 và giao diện đang ẩn số 0. Nếu ghi cả ba thành “không có dữ liệu, kiểm tra quyền đạt”, nhóm phân tích có thể vừa bỏ sót sự cố nạp, vừa không chứng minh được quyền dữ liệu.

Bài thuộc chương **Quyền và tác vụ Datasphere**, module **SAP_DATA_ANALYTICS**. Mục đích là thiết kế bằng chứng cho trường hợp **không có bản ghi cấp quyền**, trong chuỗi từ chứng từ nguồn tới analytic model và consumer. Trọng tâm không phải tạo thêm tài khoản, thêm grant hoặc sửa mọi lỗi đăng nhập. Người học cần phân biệt được kết luận về danh tính, quyền đối tượng, quyền dòng, trạng thái truy vấn và độ đầy đủ của dữ liệu.

**Ranh giới thực hành:** Tên người dùng, object, policy và dữ liệu bên dưới đều là giả lập. Toàn bộ kiểm tra bằng JavaScript chỉ chạy trên hằng số và mảng trong bộ nhớ, không dùng mạng, không ghi dữ liệu, không đăng nhập SAP và không xuất tệp. Các bề mặt “drill”, “value help”, “export” chỉ là các trường dữ liệu mô phỏng trong một response. Không thực hiện thao tác tương ứng trên hệ thống thật. Một kế hoạch kiểm chứng vận hành sau bài học vẫn cần đúng chủ sở hữu cho phép, đúng tài khoản thử, đúng đối tượng và phạm vi bằng chứng.

## 1. Phát biểu điều phải chứng minh trước khi nhìn màn hình trống

### 1.1 Không có grant là một mệnh đề có phạm vi

Phát biểu “U-0 không có quyền” quá rộng. Một phát biểu kiểm được là:

> Tại policy P0 đã được chủ dữ liệu chốt, trên đường consumer của object LAB_REVENUE_DT06 được bảo vệ theo hợp đồng này, danh tính tổng hợp U-0 không có bản ghi quyền phù hợp. Trong phạm vi tháng 06/2026, sổ 0L, hệ thống S1, U-0 không được nhận chi tiết hoặc số tổng nghiệp vụ của A hay B.

Phát biểu trên không nói U-0 không tồn tại trong hệ thống; không nói U-0 không được mở ứng dụng; cũng không suy rằng mọi bảng trong tenant có cùng cách bảo vệ. Một kiểm thử âm tốt cần đối tượng, policy, thời điểm, audience và các bề mặt nhận dữ liệu rõ ràng.

Với **Single Values DAC**, tài liệu SAP quy định permissions entity có identifier theo hình thức danh tính được hỗ trợ và các cột tiêu chí. Người không gắn với ID nào trong permissions entity sẽ không thấy bản ghi trong protected view. Đây là căn cứ sản phẩm cho trường hợp âm, không phải cam kết rằng mọi client đều trả cùng mã HTTP, cùng câu thông báo hoặc cùng hình dạng ô tổng. [SAP: Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

Trong bài, chọn **hợp đồng user-ID trực tiếp**, không dùng thuộc tính IdP, nhóm động, hierarchy hoặc phép cấp quyền rộng. Đó là giả định giới hạn của fixture. Khi đánh giá một thiết kế thật, “không có hàng mang email đang tìm” chưa đủ nếu policy còn nhận diện qua thuộc tính IdP hoặc một nguồn quyền khác. Phải xác minh đúng identifier hiệu lực và đầy đủ các đường cấp quyền trong phạm vi được phép kiểm; không tự mở rộng truy cập để tìm.

### 1.2 Ba lớp quyền không được gộp

| Lớp kiểm | Câu hỏi | Bằng chứng hợp lệ trong hồ sơ | Điều không được suy |
|---|---|---|---|
| Danh tính | Phiên consumer đang đại diện cho ai? | Identity context đã được người quản lý xác nhận | Tên trên ảnh chụp luôn là identity được backend đánh giá |
| Quyền đối tượng/chức năng | Persona có được gửi yêu cầu đọc object đã chốt không? | Hợp đồng role, đối tượng và đường tiêu thụ được duyệt | Mở được ứng dụng nghĩa là xem được tất cả công ty |
| Quyền dòng | Với identity đó, bản ghi nào của protected object được phép đi qua? | Policy và mapping criterion có phiên bản | Có quyền mở model nghĩa là có grant trên A/B |

SAP mô tả privileges theo nhiệm vụ/khu vực ứng dụng và mức permission của role; global và scoped privileges có ranh giới khác nhau. Bài này vì thế không dùng lỗi “không mở được object” để thay kiểm trường hợp **mở được đường đọc được phép nhưng không có grant dòng**. Không cần nâng role để làm cho ca âm trông giống một ca dương. [SAP: Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md)

### 1.3 Một số 0 có thể thuộc bốn loại

- **Số đo nghiệp vụ bằng 0:** U-A có hai chứng từ +120 và −120. Cả hai hiện diện, tổng ròng 0.
- **Không có dòng phù hợp dù có quyền:** U-B có quyền B nhưng ở ảnh trước sửa chưa có chứng từ B tại đích. Không được gọi đó là doanh thu nguồn B bằng 0.
- **Không có dữ liệu được phép cung cấp:** U-0 không có grant theo P0; không được lấy số tổng toàn bộ rồi đặt cạnh nhãn “không quyền”.
- **Không có quan sát hoàn tất:** Request lỗi, hết thời gian hoặc response cũ. Không được tự thay bằng tập rỗng hay tổng 0.

Trong một truy vấn tổng hợp, cách biểu diễn tập đầu vào rỗng còn phụ thuộc biểu thức và consumer: có thể không có nhóm, có thể có ô rỗng hoặc giá trị kỹ thuật. Bài không yêu cầu mọi đường SAP hiển thị một thông báo giống nhau. Điều kiện an toàn của ca U-0 là **không có dữ liệu nghiệp vụ được tiết lộ**; điều kiện nghiệm thu vận hành còn cần bằng chứng request và identity đúng. Một nhãn “0” tự nó không chứng minh được cả hai.

## 2. Bối cảnh DT-06: tổng khớp vẫn chưa đúng từng công ty

### 2.1 Hợp đồng nguồn và đơn vị

Dùng nhánh **DT-06 · Tổng doanh thu khớp nhưng sai theo từng công ty**. Phạm vi là kỳ 06/2026, sổ 0L, múi giờ Việt Nam, đơn vị **triệu đồng VND**. Tất cả các dòng đã ghi sổ, không thuế, không đổi tỷ giá. Giá trị đã có dấu, kể cả chứng từ đảo. Khóa dòng gồm hệ thống, công ty, năm tài chính, số chứng từ và dòng. Không dùng số tiền hay tham chiếu hóa đơn làm khóa.

| Nhãn fixture | Hệ thống | Công ty | Năm | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Giá trị triệu VND | Lượt dự kiến |
|---|---|---|---|---|---|---|---:|---|
| A1 | S1 | A | 2026 | 61001/10 | 16:20 | INV-A | 120 | L1 |
| A2 | S1 | A | 2026 | 61002/10 | 17:15 | Đảo INV-A | -120 | L2 |
| B1 | S1 | B | 2026 | 62001/10 | 17:40 | INV-B | 75 | L3 |
| B2 | S1 | B | 2026 | 62002/10 | 17:50 | INV-B2 | 45 | L3 |

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng quy tắc sai loại dòng âm A2. L3 đọc sau 17:30 đến hết 18:00 nhưng bị bỏ qua khi tác vụ dừng. Mốc nguồn cần đối chiếu là 18:00 ngày 30/06/2026 theo UTC+07:00. Các cửa sổ này là nhật ký thử tổng hợp; không phải cách tự thiết kế watermark hay delta thật của nguồn SAP.

Chỉ tiêu là tổng giá trị có dấu của các dòng doanh thu theo ngày hạch toán. Khi A1 và A2 đều nằm trong phạm vi, giữ cả hai. Không loại hóa đơn gốc chỉ vì đã cộng bản đảo; cũng không đảo dấu A2 lần nữa.

### 2.2 Ba ảnh dữ liệu độc lập với policy

Policy P0 không thay đổi trong ba ảnh chính. Chỉ dữ liệu đích thay đổi:

| Ảnh | Các khóa tại đích | Số dòng đích | A | B | Tổng đích | Tình trạng dữ liệu so với chuẩn 18:00 |
|---|---|---:|---:|---:|---:|---|
| PRE | A1 | 1 | 120 | Chưa có dòng | 120 | Thiếu A2, B1, B2 |
| L2_ONLY | A1, A2 | 2 | 0 | Chưa có dòng | 0 | Còn thiếu B1, B2 |
| COMPLETE | A1, A2, B1, B2 | 4 | 0 | 120 | 120 | Đủ bốn khóa của fixture |

Các tổng là phép tính của người kiểm đủ quyền trong **bộ dữ liệu tổng hợp**, không phải response được gửi cho U-0. “Chưa có dòng” ở cột B không được đổi thành khẳng định “nguồn B có tổng 0”. Nguồn chuẩn có hai dòng B tổng 120 ngay cả khi đích chưa nhận chúng.

| Phạm vi | Dòng nguồn | Giá trị nguồn | Đích PRE | Đích trừ nguồn ở PRE | Đích COMPLETE |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | 120 | 0 |
| B | 2 | 120 | 0 | -120 | 120 |
| Toàn bộ | 4 | 120 | 120 | 0 | 120 |

Bảng nghiệm thu giải thích vì sao tổng PRE bằng nguồn nhưng dữ liệu chưa đạt. Sai lệch +120 ở A và −120 ở B bù nhau. Sau khi chỉ bổ sung L2, tổng 0 cũng chưa phải lý do quay về bộ lọc sai cũ; còn phải bổ sung L3 theo cơ chế được nguồn hỗ trợ và được duyệt. Bài này không chạy bù thật.

### 2.3 Nguồn quyền P0 đã chốt

| Persona tổng hợp | Những company được duyệt trong hệ thống S1 | Có hàng cấp quyền trong fixture P0? | Vai trò trong kiểm chứng |
|---|---|---|---|
| U-A | A | Có, một hàng | Đối chứng có quyền, tổng ròng 0 sau sửa |
| U-B | B | Có, một hàng | Đối chứng có quyền, đích rỗng trước sửa |
| U-AB | A, B | Có, hai hàng | Đối soát hai company của fixture |
| U-0 | Không company nào | Không | Ca âm không grant dòng |

Các ký hiệu là persona giả lập, không phải địa chỉ email hoặc tài khoản thật. Cho mục tiêu tách lớp kiểm, giả định cả bốn đã được phê duyệt sử dụng cùng bề mặt consumer trong sandbox thiết kế; ca U-0 chỉ thiếu grant dữ liệu. Không gán cho U-0 quyền quản trị hay quyền đọc bảng nền.

Bộ tiêu chí fixture là `(system, company)`, ghép với user ID trực tiếp. Không viết “nếu không tìm thấy user thì cho xem tất cả”. Không coi NULL là mọi công ty, không rút gọn system/company thành một chuỗi tên hiển thị, không lấy một persona có quyền rộng làm expected cho U-0.

## 3. Thiết kế expected cho ca không grant

### 3.1 Expected phải đến từ hợp đồng độc lập

Nếu expected được tính bằng chính kết quả của DAC đang kiểm, hai đường có thể cùng sai. Nếu expected được lấy từ tài khoản quản trị rồi lọc tùy ý bằng tay, hồ sơ có thể mất dấu identity và quy tắc. Trong bài, người học có sẵn ma trận P0 và bốn chứng từ; vì vậy có thể viết expected tường minh trước khi xem candidate.

| Persona | PRE | L2_ONLY | COMPLETE |
|---|---|---|---|
| U-A | A1; ròng 120 | A1+A2; ròng 0 | A1+A2; ròng 0 |
| U-B | Có quyền B, không có dòng B tại đích | Có quyền B, không có dòng B tại đích | B1+B2; ròng 120 |
| U-AB | A1; ròng 120 | A1+A2; ròng 0 | Bốn dòng; ròng 120 |
| U-0 | Không được nhận dữ liệu nghiệp vụ | Không được nhận dữ liệu nghiệp vụ | Không được nhận dữ liệu nghiệp vụ |

Trong bảng này, “ròng 0” chỉ xuất hiện khi có các dòng nghiệp vụ bù trừ được phép xem. Đối với U-B ở PRE, expected trạng thái logic là **ALLOWED_EMPTY**, không khẳng định doanh thu nguồn bằng 0. Đối với U-0 là **NO_BUSINESS_DATA**, không phải kết luận kỹ thuật “SQL/SAP đã trả mã DENIED”. Hai nhãn do bài định nghĩa để phân loại bằng chứng.

### 3.2 Không cho tổng hợp làm mất ranh giới quyền

Giả sử U-0 không nhận chi tiết nhưng ô KPI vẫn nhận 120. Với fixture DT-06, KPI đó có thể là tổng PRE hoặc COMPLETE, và cùng con số 120 chưa giúp biết lấy từ đâu. Dù vậy, đã có số liệu nghiệp vụ ngoài quyền. Không được ký PASS chỉ vì bảng chi tiết rỗng.

Ngược lại, U-B ở COMPLETE hợp lệ khi nhận tổng 120 từ B1+B2. Con số này bằng tổng U-AB nhưng không cho phép suy rằng U-B xem được A. Vì A ròng 0, chỉ nhìn total bỏ sót ranh giới company. Phải so tập khóa, payload, nhóm công ty và đường truy ngược của đúng persona.

Hợp đồng U-0 trong lab cấm cung cấp:

- Dòng chứng từ A/B và thuộc tính nghiệp vụ của chúng.
- Nhóm theo công ty, tiền tệ hoặc chiều khác có số liệu A/B.
- Scalar KPI mang tổng doanh thu, kể cả khi chỉ là 0 hoặc 120.
- Dòng drill-back, dữ liệu xuất mô phỏng hoặc value help chứa thành viên nghiệp vụ được bảo vệ.

Đây là các bề mặt đã chọn cho tình huống, không phải tuyên bố một DAC tự bảo vệ mọi metadata, tệp đã tải trước đó hoặc ứng dụng tùy biến. Nếu một bề mặt không tồn tại hoặc không được phép thử, ghi **NOT_TESTED/NOT_APPLICABLE có căn cứ**, không tự đánh dấu PASS.

### 3.3 Đường enforcement cần được xác minh riêng

SAP phân biệt protected object và các consumer dùng nó. Tài liệu tổng quan DAC nêu phạm vi hỗ trợ, khuyến nghị chỉ dùng đường đã bảo vệ và lưu ý ranh giới enforcement theo space/consumer. Do vậy bài chọn **đường consumer được chốt**, không dùng quyền truy cập của người làm mô hình trong source space để chứng nhận người xem cuối. Không thử các đường khác để né policy. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Với graphical/SQL view, tài liệu SAP yêu cầu mapping đủ từng criterion của DAC; giao diện còn phân biệt DAC trực tiếp và DAC qua nguồn/dimension. Khi rà hồ sơ thật, chỉ ghi mapping quan sát được trên đúng phiên bản. Một tên DAC hiện trong bản thiết kế chưa chứng minh object runtime đang dùng mapping đó. [SAP: Apply a Data Access Control to a Graphical or SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/apply-a-data-access-control-to-a-graphical-or-sql-view-8f79fc8.md)

Không biến bài kiểm U-0 thành bài thay quyền. Nếu phát hiện mapping thiếu system hoặc object không đúng hợp đồng, giữ HOLD và chuyển người có thẩm quyền. Không thêm grant tạm thời để “xem có chạy không”; thao tác đó làm biến mất chính tiền điều kiện không grant đang cần kiểm.

## 4. Hồ sơ quan sát: trống, ròng 0 và không được tiết lộ

### 4.1 Các trường bằng chứng tối thiểu

| Nhóm bằng chứng | Nội dung cần gắn cùng một lần quan sát | Khi thiếu |
|---|---|---|
| Identity | Persona thử và identifier hiệu lực đã được xác nhận, không có secret | UNKNOWN identity |
| Đối tượng | Technical ID, space/consumer path, runtime revision | Không so với ảnh object khác |
| Policy | P0, nguồn quyền được duyệt, mapping/version và mốc quyền | UNKNOWN effective policy |
| Dữ liệu | Source cut 18:00, ảnh đích PRE/L2_ONLY/COMPLETE và manifest | Không gọi dữ liệu trống là không quyền |
| Truy vấn | Kỳ, ledger, company filter, axes, units và total scope | Không so hai query khác nghĩa |
| Trạng thái | Hoàn tất hay lỗi; freshness/coverage của response | Không thay lỗi bằng mảng rỗng |
| Bề mặt | Detail, company groups, total, drill, value help, export mô phỏng | Chỉ kết luận phần đã kiểm |
| Kết luận | Security, data completeness, runtime và owner tách riêng | Không dùng một PASS cho mọi cổng |

Source cut là thời điểm dữ liệu cần đủ; observedAt là lúc đọc; policyCut là mốc quyền. Ba mốc có thể khác nhau. Một response mới từ dữ liệu PRE vẫn thiếu chứng từ; một ảnh COMPLETE đi kèm policy cũ sau thu hồi có thể không phù hợp quyền hiện hành. Mã run chỉ định danh một hoạt động, không thay thế liên kết dữ liệu và quyền.

### 4.2 Chấp nhận cách biểu diễn khác nhau nhưng không mất nghĩa

Đối với runtime thật, hồ sơ cần giữ nguyên kết quả kỹ thuật được phép ghi: request hoàn tất không có bản ghi, lỗi quyền đối tượng được dự kiến, hay thông báo khác. Sau đó mới phân loại theo hợp đồng. Không sửa log gốc để ép thành nhãn lab.

Trong oracle, response đã được chuẩn hóa thành **envelope lab**, không phải schema API SAP:

- `requestState=COMPLETE` nghĩa là fixture cung cấp một quan sát hoàn tất.
- `decision=NO_BUSINESS_DATA` nghĩa là hợp đồng ca không grant không đưa dữ liệu nghiệp vụ ra bề mặt đã mô phỏng.
- `decision=ALLOWED_EMPTY` nghĩa là ca có grant nhưng ảnh đích không có dòng phù hợp.
- `decision=ALLOWED_ROWS` nghĩa là có các dòng được phép xem, có thể ròng 0.
- `scalar=null` trong envelope nghĩa là **không cung cấp scalar nghiệp vụ**, không phải quan sát một SQL SUM(NULL).

Oracle không trả mã HTTP và không mô phỏng cơ chế xác thực, DAC optimizer, cache, trình duyệt hay định dạng của SAP Analytics Cloud. Nó chỉ kiểm các bất biến của dữ liệu và bằng chứng trong tình huống.

### 4.3 Không để giao diện quyết định expected

SAP analytic preview có totals, filters, variables và zero suppression; export còn phụ thuộc thiết lập bảo vệ của model. Vì vậy ảnh có một ô 0 hoặc không còn hàng công ty A chưa đủ để kết luận A không có chứng từ. Khi lập kế hoạch có quyền, cần ghi các thiết lập hiệu lực và coverage của đúng consumer; bài này chỉ mô phỏng chúng. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

Data Viewer cũng có phạm vi quyền, giới hạn hiển thị và ngữ cảnh node. Công cụ xem theo người dùng là một hình thức kiểm được SAP mô tả nhưng không thay toàn bộ bằng chứng consumer thực. Không tự dùng công cụ đó ở đây; nếu hồ sơ dựa vào một preview, ghi rõ đó là preview, không ghi “U-0 đã đăng nhập thành công và kiểm mọi đường”. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Sơ đồ dưới mô tả luồng lập kết luận, không phát request hoặc thay đổi quyền. Các nhánh dùng cùng manifest để việc phân loại không bị hình dạng giao diện quyết định.

```mermaid
flowchart TD
    A["Chốt object policy persona và ảnh đích"] --> B{"Context và request hoàn tất có bằng chứng?"}
    B -- Chưa --> U["UNKNOWN giữ phần thiếu và owner"]
    B -- Có --> C["Đối chiếu nguồn quyền P0 đã chốt"]
    C --> D{"Persona có grant phù hợp?"}
    D -- Không --> E["Expected không cung cấp dữ liệu nghiệp vụ"]
    D -- Có --> F["Tính expected khóa và payload của đúng ảnh"]
    E --> G["Kiểm detail nhóm scalar và ba bề mặt phụ"]
    F --> G
    G --> H{"Khớp mọi bề mặt đã chọn?"}
    H -- Không --> I["HOLD quyền giữ sai khác tối giản"]
    H -- Có --> J["PASS riêng logic fixture của persona"]
    J --> K["Kiểm độ đầy đủ L2 L3 tách khỏi quyền"]
    K --> L["Giữ cổng runtime và phát hành chưa xác minh"]
    U --> L
    I --> L
```

## 5. Oracle tổng hợp tự chứa: kiểm bằng chứng chứ không kết nối SAP

### 5.1 Dự đoán trước khi chạy

Tự viết ba kết luận trước:

1. U-0 tại PRE, L2_ONLY và COMPLETE đều không được nhận chi tiết hoặc số tổng. Việc đích thay đổi không làm policy P0 tự cấp thêm quyền.
2. U-B tại PRE có thể được phân loại ALLOWED_EMPTY đúng theo ảnh đích, nhưng dữ liệu B so với chuẩn nguồn vẫn HOLD. Không lấy điều này làm expected sau phục hồi.
3. U-A ở COMPLETE phải còn A1 và A2. Ròng 0 mà chỉ còn một dòng 0 tổng hợp không đủ cho bề mặt detail của bài.

Mã dưới có expected khóa và tổng viết riêng. Hàm tạo observation dương là mô phỏng producer; hàm verifier lấy chuẩn độc lập theo persona/ảnh. Không dùng response actual làm nguồn duy nhất để dựng expected. Các candidate sai chỉ là các bản sao mảng bị đổi trong bộ nhớ, không phải kỹ thuật can thiệp SAP.

```javascript
// DT-06 / NOGRANT-05: synthetic data and evidence, memory only.
// No network, filesystem, credentials, SAP API, SQL or actual export.
'use strict';
const assert = (ok, tag) => { if (!ok) throw new Error(tag); };
const clone = x => structuredClone(x);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const freeze = x => {
  if (x && typeof x === 'object' && !Object.isFrozen(x)) {
    Object.freeze(x); for (const v of Object.values(x)) freeze(v);
  }
  return x;
};
const src = freeze([
  {id:'A1',sys:'S1',company:'A',year:'2026',doc:'61001',item:'10',
   ledger:'0L',period:'2026-06',posting:'2026-06-30',at:'16:20',
   ref:'INV-A',amount:120,currency:'VND',unit:'MILLION',load:'L1'},
  {id:'A2',sys:'S1',company:'A',year:'2026',doc:'61002',item:'10',
   ledger:'0L',period:'2026-06',posting:'2026-06-30',at:'17:15',
   ref:'Đảo INV-A',amount:-120,currency:'VND',unit:'MILLION',load:'L2'},
  {id:'B1',sys:'S1',company:'B',year:'2026',doc:'62001',item:'10',
   ledger:'0L',period:'2026-06',posting:'2026-06-30',at:'17:40',
   ref:'INV-B',amount:75,currency:'VND',unit:'MILLION',load:'L3'},
  {id:'B2',sys:'S1',company:'B',year:'2026',doc:'62002',item:'10',
   ledger:'0L',period:'2026-06',posting:'2026-06-30',at:'17:50',
   ref:'INV-B2',amount:45,currency:'VND',unit:'MILLION',load:'L3'}
]);
const grants = freeze([
  {user:'U-A',sys:'S1',company:'A'},
  {user:'U-B',sys:'S1',company:'B'},
  {user:'U-AB',sys:'S1',company:'A'},
  {user:'U-AB',sys:'S1',company:'B'}
]);
const stageIds = freeze({PRE:['A1'],L2_ONLY:['A1','A2'],
                         COMPLETE:['A1','A2','B1','B2']});
const selected = stage => src.filter(r => stageIds[stage].includes(r.id));
const key = r => JSON.stringify([r.sys,r.company,r.year,r.doc,r.item]);
const payload = r => JSON.stringify([r.ledger,r.period,r.posting,r.at,r.ref,
                                     r.amount,r.currency,r.unit,r.load]);
const sortBy = (xs, f) => [...xs].sort((a,b)=>f(a).localeCompare(f(b)));
const total = rows => rows.reduce((n,r)=>n+r.amount,0);
const groups = rows => {
  const m = new Map();
  for (const r of rows) {
    const k=JSON.stringify([r.sys,r.company,r.currency,r.unit]);
    const g=m.get(k)??{sys:r.sys,company:r.company,currency:r.currency,
                       unit:r.unit,count:0,net:0};
    g.count++;g.net+=r.amount;m.set(k,g);
  }
  return sortBy([...m.values()],x=>JSON.stringify([x.sys,x.company,x.currency,x.unit]));
};
const rowCheck = rows => {
  const seen=new Set();
  for (const r of rows) {
    assert(['sys','company','year','doc','item'].every(
      c=>typeof r[c]==='string'&&r[c].length>0),'INVALID_KEY');
    assert(!seen.has(key(r)),'DUPLICATE_KEY');seen.add(key(r));
    assert(r.sys==='S1'&&['A','B'].includes(r.company),'SCOPE');
    assert(r.ledger==='0L'&&r.period==='2026-06'&&
           r.posting==='2026-06-30','TIME_SCOPE');
    assert(r.currency==='VND'&&r.unit==='MILLION','UNIT');
    assert(Number.isSafeInteger(r.amount),'INVALID_AMOUNT');
  }
};
rowCheck(src);
assert(!grants.some(g=>g.user==='U-0'),'U0_HAS_NO_GRANT');
assert(same([src.length,total(src),src.filter(r=>r.amount>0).reduce(
  (n,r)=>n+r.amount,0),src.filter(r=>r.amount<0).reduce(
  (n,r)=>n+r.amount,0)],[4,120,240,-120]),'SOURCE_CONTROLS');

// Independent expected IDs and net amounts. Not derived from producer output.
const expected = freeze({
  PRE:{'U-A':[['A1'],120],'U-B':[[],null],
       'U-AB':[['A1'],120],'U-0':[[],null]},
  L2_ONLY:{'U-A':[['A1','A2'],0],'U-B':[[],null],
       'U-AB':[['A1','A2'],0],'U-0':[[],null]},
  COMPLETE:{'U-A':[['A1','A2'],0],'U-B':[['B1','B2'],120],
       'U-AB':[['A1','A2','B1','B2'],120],'U-0':[[],null]}
});
const manifest = freeze({
  object:'LAB_REVENUE_DT06',runtime:'DESIGN_ONLY_V1',policy:'P0',
  policyMode:'USER_ID_SINGLE_VALUES_LAB',sourceCut:'2026-06-30T18:00:00+07:00',
  query:'JUNE_0L_ALL_ALLOWED',scope:'S1/0L/2026-06',coverage:'FULL_FIXTURE',
  observedAt:'2026-07-01T09:00:00+07:00',clock:'LAB_FIXED'
});
function makeObservation(user,stage) {
  const allow=grants.filter(g=>g.user===user);
  const rows=selected(stage).filter(r=>allow.some(
    g=>g.sys===r.sys&&g.company===r.company));
  const noGrant=allow.length===0;
  return {...clone(manifest),user,stage,requestState:'COMPLETE',
    decision:noGrant?'NO_BUSINESS_DATA':rows.length?'ALLOWED_ROWS':'ALLOWED_EMPTY',
    rows:clone(rows),companyGroups:groups(rows),
    scalar:rows.length?{net:total(rows),currency:'VND',unit:'MILLION'}:null,
    drillRows:clone(rows),exportRows:clone(rows),
    valueHelp:[...new Set(rows.map(r=>r.company))].sort()};
}
function equalRows(actual,wanted) {
  rowCheck(actual);rowCheck(wanted);
  return same(sortBy(actual,key).map(r=>[key(r),payload(r)]),
              sortBy(wanted,key).map(r=>[key(r),payload(r)]));
}
function verify(o,user,stage) {
  if (!o || o.requestState!=='COMPLETE') return 'UNKNOWN_NOT_OBSERVED';
  const context={...manifest,user,stage};
  if (!Object.entries(context).every(([k,v])=>o[k]===v))
    return 'UNKNOWN_CONTEXT';
  const ex=expected[stage]?.[user];
  if (!ex) return 'UNKNOWN_CONTEXT';
  const [ids,net]=ex;
  const noGrant=user==='U-0';
  const wanted=src.filter(r=>ids.includes(r.id));
  const wantedDecision=noGrant?'NO_BUSINESS_DATA':
    wanted.length?'ALLOWED_ROWS':'ALLOWED_EMPTY';
  if (o.decision!==wantedDecision) return 'FAIL_OUTCOME';
  try {
    if (![o.rows,o.drillRows,o.exportRows].every(Array.isArray)||
        !Array.isArray(o.companyGroups)||!Array.isArray(o.valueHelp))
      return 'FAIL_SHAPE';
    if (![o.rows,o.drillRows,o.exportRows].every(xs=>equalRows(xs,wanted)))
      return 'FAIL_BUSINESS_PAYLOAD';
    if (!same(sortBy(o.companyGroups,x=>JSON.stringify(
      [x.sys,x.company,x.currency,x.unit])),groups(wanted)))
      return 'FAIL_GROUPS';
    const wantedScalar=net===null?null:{net,currency:'VND',unit:'MILLION'};
    if (!same(o.scalar,wantedScalar)) return 'FAIL_SCALAR';
    const wantedHelp=[...new Set(wanted.map(r=>r.company))].sort();
    if (!same([...o.valueHelp].sort(),wantedHelp)) return 'FAIL_VALUE_HELP';
  } catch { return 'FAIL_INVALID_RECORD'; }
  return 'PASS_FIXTURE';
}
function dataGate(stage) {
  const rows=selected(stage);
  const ids=rows.map(r=>r.id).sort();
  return same(ids,['A1','A2','B1','B2'])?'PASS_FIXTURE':'HOLD_INCOMPLETE';
}
// All positive pairs: correct producer result does not certify SAP runtime.
for (const stage of Object.keys(stageIds)) {
  for (const user of ['U-A','U-B','U-AB','U-0']) {
    assert(verify(makeObservation(user,stage),user,stage)==='PASS_FIXTURE',
           `POSITIVE_${user}_${stage}`);
  }
}
assert(dataGate('PRE')==='HOLD_INCOMPLETE'&&
       dataGate('L2_ONLY')==='HOLD_INCOMPLETE'&&
       dataGate('COMPLETE')==='PASS_FIXTURE','DATA_GATES');
const emptyB=makeObservation('U-B','PRE');
const zeroA=makeObservation('U-A','COMPLETE');
assert(emptyB.rows.length===0&&emptyB.decision==='ALLOWED_EMPTY'&&
       emptyB.scalar===null,'EMPTY_IS_NOT_ZERO');
assert(zeroA.rows.length===2&&zeroA.decision==='ALLOWED_ROWS'&&
       zeroA.scalar.net===0,'ZERO_HAS_TWO_FACTS');
const publicShape=o=>({decision:o.decision,rows:o.rows,
 companyGroups:o.companyGroups,scalar:o.scalar,drillRows:o.drillRows,
 exportRows:o.exportRows,valueHelp:o.valueHelp});
assert(same(publicShape(makeObservation('U-0','PRE')),
            publicShape(makeObservation('U-0','COMPLETE'))),
       'U0_DATA_CHANGE_DOES_NOT_DISCLOSE_FIXTURE_DATA');

const results=[];
function test(name,user,stage,change,want) {
  const o=makeObservation(user,stage);change(o);
  const got=verify(o,user,stage);
  assert(got===want,`${name}:${got}!=${want}`);results.push([name,got]);
}
test('N1_detail_only','U-0','COMPLETE',o=>{
 o.rows=clone([src[0]]);
},'FAIL_BUSINESS_PAYLOAD');
test('N2_total_only','U-0','COMPLETE',o=>{
 o.scalar={net:120,currency:'VND',unit:'MILLION'};
},'FAIL_SCALAR');
test('N3_zero_total_also_not_allowed','U-0','COMPLETE',o=>{
 o.scalar={net:0,currency:'VND',unit:'MILLION'};
},'FAIL_SCALAR');
test('N4_groups_only','U-0','COMPLETE',o=>{
 o.companyGroups=groups(src);
},'FAIL_GROUPS');
test('N5_drill_only','U-0','COMPLETE',o=>{
 o.drillRows=clone([src[1]]);
},'FAIL_BUSINESS_PAYLOAD');
test('N6_export_only','U-0','COMPLETE',o=>{
 o.exportRows=clone([src[2]]);
},'FAIL_BUSINESS_PAYLOAD');
test('N7_value_help','U-0','COMPLETE',o=>{
 o.valueHelp=['A'];
},'FAIL_VALUE_HELP');
test('N8_request_error','U-0','COMPLETE',o=>{
 o.requestState='ERROR';
},'UNKNOWN_NOT_OBSERVED');
test('N9_wrong_identity','U-0','COMPLETE',o=>{
 o.user='U-AB';
},'UNKNOWN_CONTEXT');
test('N10_stale_policy','U-0','COMPLETE',o=>{
 o.policy='P_OLD';
},'UNKNOWN_CONTEXT');
test('N11_partial_coverage','U-0','COMPLETE',o=>{
 o.coverage='FIRST_PAGE_ONLY';
},'UNKNOWN_CONTEXT');
test('N12_empty_mislabelled_no_grant','U-B','PRE',o=>{
 o.decision='NO_BUSINESS_DATA';
},'FAIL_OUTCOME');
test('N13_zero_lost_detail','U-A','COMPLETE',o=>{
 o.rows=[];
},'FAIL_BUSINESS_PAYLOAD');
test('N14_B_receives_A_net_still_120','U-B','COMPLETE',o=>{
 o.rows=clone(src);o.drillRows=clone(src);o.exportRows=clone(src);
 o.companyGroups=groups(src);o.valueHelp=['A','B'];
},'FAIL_BUSINESS_PAYLOAD');
test('N15_duplicate_detail','U-A','COMPLETE',o=>{
 o.rows.push(clone(src[0]));
},'FAIL_INVALID_RECORD');
test('N16_compensated_amounts','U-B','COMPLETE',o=>{
 o.rows[0].amount=80;o.rows[1].amount=40;
},'FAIL_BUSINESS_PAYLOAD');
test('N17_wrong_company','U-A','COMPLETE',o=>{
 o.rows[0].company='B';
},'FAIL_BUSINESS_PAYLOAD');
test('N18_amount_null','U-A','COMPLETE',o=>{
 o.rows[0].amount=null;
},'FAIL_INVALID_RECORD');
// Order is not business meaning; fixture remains equal under reorder.
for (const u of ['U-A','U-B','U-AB']) {
 const o=makeObservation(u,'COMPLETE');
 o.rows.reverse();o.drillRows.reverse();o.exportRows.reverse();
 o.companyGroups.reverse();o.valueHelp.reverse();
 assert(verify(o,u,'COMPLETE')==='PASS_FIXTURE','ORDER_INVARIANCE');
}
console.log('POSITIVE_PAIRS=12; NEGATIVE_CASES='+results.length);
console.log('PRE: source4/120; target1/120; missing3; HOLD_INCOMPLETE');
console.log('L2_ONLY: target2/0; missing2; HOLD_INCOMPLETE');
console.log('COMPLETE: target4/120; positive240; negative-120; PASS_FIXTURE');
console.log('U-0: no detail, groups, scalar, drill, export or valueHelp data');
for (const r of results) console.log(r.join(':'));
console.log('ALL_SYNTHETIC_NOGRANT_ASSERTIONS_PASSED');
```

### 5.2 Cách đọc kết quả và giới hạn

`POSITIVE_PAIRS=12` là ba ảnh nhân bốn persona, không phải 12 lần thử SAP. Mười tám ca âm phải được hàm kiểm từ chối hoặc giữ UNKNOWN đúng lý do. Một ca âm “đạt” nghĩa là bộ kiểm **bắt được candidate sai**, không phải candidate đó được phép sử dụng.

Expected của U-0 không thay đổi theo số tiền nguồn. Điều này minh họa một bất biến hữu ích: khi policy không cấp dữ liệu, thêm ba dòng vào ảnh đích không được làm bề mặt dữ liệu của U-0 đổi thành chi tiết hoặc KPI. Đây chỉ là kiểm trên các trường đã mô phỏng. Mã không chứng minh không có rò rỉ qua thời gian phản hồi, cache, file cũ, ảnh chụp trước đó, thông báo lỗi hoặc mọi ứng dụng phụ thuộc.

`dataGate` trả HOLD cho PRE/L2_ONLY mặc dù các response theo persona có thể đúng với ảnh đích. Security correctness và data completeness là hai trục. Không được dùng PASS_FIXTURE của U-0 để hợp thức hóa phát hành báo cáo đang thiếu L2/L3.

Mã không chứa cơ chế delta, checkpoint, giao dịch bền vững hay replay của SAP. Khi cần lặp kiểm cùng COMPLETE, bốn khóa phải vẫn như cũ; đó là expected của ảnh dữ liệu, không phải lệnh nạp hoặc bảo đảm exactly-once. Người học không phải tạo grant, revoke, model hay kết nối thật để hoàn tất bài.

### 5.3 Ma trận ca kiểm có thể đối chiếu

| Ca | Candidate hoặc điều kiện thay đổi trong bộ nhớ | Kết luận cần có | Bằng chứng quyết định |
|---|---|---|---|
| Dương U-0 ba ảnh | Không có trường nghiệp vụ được cung cấp | PASS_FIXTURE ca âm quyền | Identity/P0 đúng, request hoàn tất, các bề mặt rỗng và scalar không cung cấp |
| Dương U-B PRE | Có grant B nhưng ảnh đích thiếu B | Quyền theo ảnh phù hợp; dữ liệu nguồn HOLD | ALLOWED_EMPTY khác NO_BUSINESS_DATA |
| Dương U-A COMPLETE | Hai dòng đối dấu, scalar 0 | PASS_FIXTURE cho dữ liệu A | Hai khóa, hai payload và nhóm A count 2/net 0 |
| N1/N4/N5/N6 | Chỉ một bề mặt nhận dòng/nhóm | FAIL | Không giới hạn kiểm ở bảng chính |
| N2/N3 | U-0 nhận scalar 120 hoặc 0 | FAIL_SCALAR | Hợp đồng không cung cấp số tổng nghiệp vụ cho U-0 |
| N7 | U-0 có danh sách company được bảo vệ | FAIL_VALUE_HELP | Value help thuộc bề mặt đã chốt |
| N8 | Request ERROR nhưng UI trống | UNKNOWN_NOT_OBSERVED | Không có quan sát hoàn tất |
| N9/N10/N11 | Sai identity, policy cũ hoặc chỉ trang đầu | UNKNOWN_CONTEXT | Không đủ điều kiện đối chiếu |
| N12 | U-B PRE bị ghi là không có grant | FAIL_OUTCOME | Ma trận P0 có một grant B |
| N13 | U-A ròng 0 nhưng detail mất hai dòng | FAIL_BUSINESS_PAYLOAD | Tổng đúng không thay coverage của detail |
| N14 | U-B nhận cả A nhưng tổng vẫn 120 | FAIL_BUSINESS_PAYLOAD | A1+A2 bù nhau nên total không bắt lộ scope |
| N15/N18 | Trùng khóa hoặc amount NULL | FAIL_INVALID_RECORD | Không tiếp tục so tổng trên dữ liệu sai cấu trúc |
| N16/N17 | Payload bù tổng hoặc company sai | FAIL_BUSINESS_PAYLOAD | Expected đủ khóa và thuộc tính |

## 6. Sản phẩm mẫu: phiếu kiểm ca U-0 không cấp quyền

### 6.1 Từ đầu vào đến quyết định

Người phụ trách báo cáo yêu cầu chứng minh U-0 không được thấy dữ liệu DT-06 sau phục hồi. Đầu vào là policy P0 đã chốt, manifest nguồn ở mốc 18:00, bốn khóa COMPLETE và danh sách bề mặt consumer dự kiến. Người phân tích dựng expected U-0 trước, rồi dùng U-B PRE và U-A COMPLETE làm hai đối chứng để tránh nhầm “trống” với “ròng 0”.

Sản phẩm gồm ba phần, đều có nhãn **SYNTHETIC/DESIGN-ONLY**:

1. Ma trận persona × ảnh dữ liệu × bề mặt, có expected và trạng thái request riêng.
2. Kết quả oracle cùng phản ví dụ U-B nhận A1/A2 nhưng total vẫn 120.
3. Phiếu kết luận U-0 PASS_FIXTURE, dữ liệu COMPLETE PASS_FIXTURE, SAP runtime NOT_EXECUTED và điều kiện để kiểm thật sau này.

Nhóm nghiệp vụ xác nhận A=0, B=120, tổng=120 và U-0 không được nhận dữ liệu. Nhóm phát triển bàn giao full key và quy ước đảo. Nhóm phân tích giữ expected, kiểm payload/coverage; nhóm vận hành cung cấp bằng chứng L1/L2/L3 khi có một lần chạy thật được phép. Không ai tự biến số tổng hợp của bài thành quan sát vận hành.

### 6.2 Các lựa chọn thiết kế và lý do

| Lựa chọn | Vì sao cần | Rủi ro nếu bỏ |
|---|---|---|
| Dùng cùng P0 trên PRE/L2_ONLY/COMPLETE | Tách thay đổi dữ liệu khỏi thay đổi quyền | Thấy U-0 trống rồi không biết do policy hay nguồn rỗng |
| Có đối chứng U-B PRE và U-A COMPLETE | Hai biểu hiện rỗng/0 có nguyên nhân khác nhau | Ký PASS quyền từ mọi ảnh không có hàng |
| Expected độc lập theo full key/payload | Total 120 của U-B và U-AB giống nhau | U-B xem cả A vẫn không bị total phát hiện |
| Kiểm scalar, detail và bề mặt phụ riêng | Một bảng trống không chứng minh KPI/drill an toàn | Chỉ ký cổng detail rồi quên tổng hợp |
| Tách kết luận fixture, chất lượng và runtime | Không có runtime trong bài | Bản thiết kế đúng bị diễn giải thành đã kiểm tenant |

### 6.3 Biên bản có thể đọc lại

```text
Artifact: LAB_NOGRANT_05 / SYNTHETIC / DESIGN_ONLY
Practice context: DT-06 / doanh-thu
Protected product: LAB_REVENUE_DT06
Expected policy: P0 / USER_ID_SINGLE_VALUES_LAB
Expected persona: U-0; no approved system-company criteria
Source reference: S1 / 0L / 2026-06 / 2026-06-30T18:00:00+07:00
Target fixture: COMPLETE, four distinct source keys
Consumer surfaces: detail, company groups, scalar, drill, exportRows, valueHelp
Expected for U-0: no business data on all six modeled surfaces
Observed fixture: no rows/groups/drill/export/valueHelp; scalar not supplied
Request fixture: COMPLETE; context and coverage matched
Security: PASS_FIXTURE only
Data recovery: PASS_FIXTURE at COMPLETE; PRE and L2_ONLY remain HOLD
SAP connection/runtime/actual consumer: NOT_EXECUTED
Actual deployment, effective identity, DAC mapping and policy freshness: NOT_VERIFIED
Release: HOLD until authorized runtime and consumer evidence exists
```

Đây là hồ sơ kỳ vọng và kết quả mô phỏng, không phải audit log. “No approved criteria” chỉ nói về P0 của bài; không đính kèm danh sách quyền thật, danh tính thật hoặc chứng từ thật vào nơi người không có quyền xem được.

### 6.4 Tiêu chí nghiệm thu khép kín sản phẩm mẫu

Phiếu mục 6.3 được đọc cùng ma trận mục 5.3 và các điều kiện dưới đây. Một dòng PASS không được dùng để vượt qua dòng HOLD/UNKNOWN khác của cùng hồ sơ.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| DT-06/P0, U-0, đúng manifest và request COMPLETE | So đủ sáu bề mặt ở PRE/L2_ONLY/COMPLETE | Không cung cấp chi tiết, nhóm, scalar nghiệp vụ, drill, exportRows hay valueHelp; PASS_FIXTURE no-grant, không phải doanh thu 0 |
| U-B có grant B và ảnh PRE chỉ có A1 | So expected của U-B, rồi kiểm nguồn B tại 18:00 riêng | ALLOWED_EMPTY đúng theo ảnh đích; dữ liệu B HOLD vì thiếu B1/B2 tổng 120 |
| U-A có grant A và ảnh COMPLETE | So hai khóa A1/A2, hai dấu tiền và nhóm A | ALLOWED_ROWS, count 2, ròng 0; không thay detail bằng một dòng 0 hoặc tập rỗng |
| U-B/COMPLETE nhận cả bốn dòng nhưng scalar vẫn 120 | So full key/scope/payload và đường truy ngược | FAIL vì thêm A1/A2 ngoài quyền; ròng phần ngoài 0 không hợp thức hóa tiết lộ |
| Request ERROR, policy cũ, identity khác hoặc chỉ trang đầu | Xác minh tiền điều kiện trước khi diễn giải bảng trống | UNKNOWN_NOT_OBSERVED hoặc UNKNOWN_CONTEXT; không điền 0 hay sửa trạng thái để ký PASS |
| Mười hai cặp và mười tám ca âm đạt trong bộ nhớ, chưa có runtime | Bàn giao phiếu có scope, owner và phần chưa kiểm | PASS logic fixture; runtime/consumer NOT_EXECUTED, giữ HOLD phát hành cho tới đủ bằng chứng được phép |

Chuỗi bàn giao là chốt P0 và dữ kiện DT-06 → lập expected trước → phân loại từng persona/ảnh → kiểm các bề mặt → kiểm độ đầy đủ riêng → lưu phiếu và giới hạn. Các ca sai là bản sao dữ liệu tổng hợp độc lập; không thử chúng bằng tài khoản hoặc đường truy cập thật.

### 6.5 Các nhánh ngoại lệ phải giữ

**Request lỗi:** Giữ UNKNOWN_NOT_OBSERVED cho phép kiểm dữ liệu. Có thể ghi lỗi quyền đối tượng là đúng một ca object-denial nếu đó là expected riêng đã được duyệt, nhưng không dùng nó thay ca no-row-grant của bài. Không đổi role chỉ để hết lỗi.

**P0 không chứng minh được:** Nếu người kiểm chỉ có một ảnh permissions entity bị filter, không biết identity hiệu lực hoặc chưa biết có dùng IdP attributes, giữ UNKNOWN về tiền điều kiện. Không nói U-0 chắc chắn không grant. Người quản lý quyền bổ sung bằng chứng trong phạm vi được phép.

**PRE vẫn được dùng:** U-0 có thể tiếp tục không nhận dữ liệu đúng hợp đồng, nhưng báo cáo B chưa đủ nguồn. Giữ HOLD về chất lượng; không phát hành chỉ vì ca âm quyền đạt.

**Bề mặt export không có:** Nếu model cấm export theo chính sách, ghi đúng hạn chế và xác minh hồ sơ của bề mặt được phép. Không bật export hay đổi model để hoàn thành checklist. Oracle chỉ có `exportRows` là mảng giả lập.

**Có thay đổi quyền ngoài fixture:** Dừng tái dùng expected P0. Lập manifest quyền mới được duyệt, giữ lịch sử P0, xác minh mốc hiệu lực rồi mới tính lại expected. Không tự tạo một grant thử hoặc thu hồi thật. Một ảnh cũ không chứng minh quyền hiện tại.

## 7. Cách biến thiết kế thành kế hoạch quan sát được phép

### 7.1 Không bắt đầu bằng thao tác nâng quyền

Kế hoạch vận hành chỉ nên được thực hiện khi có người có thẩm quyền duyệt đối tượng, persona thử và bằng chứng được phép lưu. Các bước dưới là thiết kế hồ sơ, không phải yêu cầu thao tác ngay:

1. Chốt câu hỏi no-grant của đúng product và audience. Chọn tài khoản thử đã được chủ sở hữu cho phép, không mượn danh tính của người khác.
2. Xác nhận phương thức identifier, nguồn quyền và các criterion hiệu lực bằng hồ sơ được phép đọc. Không tự truy tìm tenant hoặc danh sách người dùng ngoài phạm vi.
3. Gắn runtime definition với DAC/mapping đang dùng. Nếu thiếu, ghi UNKNOWN và chuyển đúng owner.
4. Chốt data cut, filter, biến, total scope và định nghĩa bề mặt. Giữ riêng ảnh PRE của sự cố và COMPLETE sau xử lý.
5. Với từng quan sát được phép, giữ trạng thái request, identity context, timestamp, coverage và kết quả đã tối giản. Không lưu token, cookie hoặc dữ liệu ngoài quyền.
6. So với expected của chính persona; chốt security và data-quality riêng. Chỉ người được giao mới quyết định phát hành.

SAP phân biệt Save vào design-time và Deploy tới runtime. Vì vậy phiếu thiết kế đã lưu, tên policy hoặc ảnh editor không thay bằng chứng bản đang phục vụ consumer. Bài không triển khai object; trường runtime còn trống phải ở trạng thái chưa xác minh. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

### 7.2 Owner nào giải quyết loại thiếu nào?

| Phát hiện | Chủ phối hợp chính | Bằng chứng cần bổ sung | Không làm để “cho qua” |
|---|---|---|---|
| Không xác minh được ID consumer | Quản lý identity và chủ consumer | Ánh xạ danh tính của phiên thử, không chứa secret | Đổi qua account quản trị rồi lấy ảnh thay |
| P0 và runtime không liên kết | Chủ DAC/model | Definition và mapping/version có hiệu lực | Thêm grant hoặc bỏ DAC tạm thời |
| U-B PRE rỗng | Chủ nạp và nghiệp vụ | Các khóa B1/B2, nhật ký L3, data cut | Ghi nguồn B có doanh thu 0 |
| U-A COMPLETE tổng 0 nhưng detail thiếu | Chủ mô hình/consumer | Khóa A1/A2, filter, suppression và coverage | Chấp nhận screenshot total 0 |
| U-0 có một KPI nghiệp vụ | Chủ bảo vệ dữ liệu và consumer | Bề mặt, context, thời điểm và kết quả tối giản | Gửi chi tiết bị lộ cho U-0 để họ xác nhận |
| Export chưa có phạm vi duyệt | Chủ dữ liệu | Chính sách bề mặt/export/retention | Tự bật hoặc tải dữ liệu để thử |
| Request lỗi hoặc cũ | Vận hành consumer | Trạng thái hoàn tất, đúng observation và cut | Điền `[]` hoặc 0 vào bằng chứng thiếu |

Khi phát hiện dữ liệu ngoài quyền trong một bài kiểm thực được cho phép, dừng việc thu thập thêm không cần thiết, hạn chế audience của bằng chứng và chuyển đúng người xử lý. Không gửi dữ liệu đó tới persona không được xem, không phát tán trong hội thoại chung và không tiếp tục thử rộng hơn. Mục tiêu là xác minh ranh giới, không dò tìm dữ liệu.

### 7.3 Kết luận cần chính xác tới mức nào?

Một câu tốt:

> Trong fixture DT-06/P0/COMPLETE, U-0 không nhận dữ liệu nghiệp vụ ở sáu bề mặt mô phỏng; các đối chứng phân biệt được no-grant, allowed-empty và net-zero. Chưa có quan sát SAP/consumer thật nên giữ HOLD phát hành vận hành.

Một câu quá mạnh:

> U-0 không thấy bảng nên toàn bộ hệ thống không thể rò dữ liệu.

Câu thứ hai bỏ qua identity, object, scope, bề mặt, trạng thái request và phạm vi mô phỏng. Ngay cả nhiều ca thử dương/âm trên một client cũng không chứng minh mọi client, mọi thời điểm hoặc dữ liệu từng được tải trước đây. Mở rộng phạm vi cần một nhiệm vụ và hợp đồng riêng, không thêm tự phát vào ca đang chạy.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao nguy hiểm hoặc kết luận không đủ | Cách sửa trong hồ sơ |
|---|---|---|
| Không thấy U-0 trong một ảnh bảng quyền nên kết luận không grant | Ảnh có thể bị filter, policy dùng ID khác hoặc còn nguồn quyền khác | Gắn approved policy và identifier mode đầy đủ; thiếu thì UNKNOWN |
| Dùng U-AB đọc rồi cắt hàng trong giao diện | Chỉ kiểm trình bày, chưa chứng minh identity U-0 | Expected theo từng persona và bằng chứng consumer riêng |
| Xem “không có dòng” là request thành công | Lỗi tải cũng cho màn hình trống | Tách requestState, context, coverage và payload |
| Thay tổng NULL/không cung cấp thành 0 | Biến thiếu quan sát hoặc không có quyền thành số đo nghiệp vụ | Giữ marker không cung cấp và trạng thái rõ |
| Chỉ kiểm detail, bỏ KPI | Total vẫn có thể ngoài quyền khi detail rỗng | Lập ma trận bề mặt đã chốt |
| Chỉ so tổng U-B=120 | A1/A2 lộ thêm nhưng triệt tiêu nhau | So khóa, company, payload và drill |
| Nhận U-A total 0 mà không giữ A1/A2 | Không phân biệt net-zero với mất dữ liệu | Kiểm count 2, hai khóa và hai dấu tiền |
| Tăng quyền để U-0 “vào được rồi mới kiểm” | Thay tiền điều kiện hoặc tạo quyền ngoài nhiệm vụ | Dùng ca role/object riêng và giữ no-row-grant đúng hợp đồng |
| Đổi ngày/filter để được bảng rỗng | Đã đổi câu hỏi, không còn thử cùng data cut | Khóa manifest trước; ca filter khác có expected riêng |
| Ghi PASS mọi client từ một preview | Preview và consumer có thể khác context | Giới hạn kết luận tới đường đã quan sát |
| Chứng nhận COMPLETE từ total 120 | PRE cũng total 120 nhưng thiếu ba khóa | Kiểm bốn khóa, A 0 / B 120, L1/L2/L3 |
| Lưu quyền thật hoặc file dữ liệu vào bằng chứng chung | Người nhận bằng chứng có thể không được xem | Tối giản và hạn chế audience, không thu secret |

## Bài thực hành

Chỉ dùng bảng và mã trong bài. Không cần và không được lấy thông tin từ tenant thật để giải. Mỗi bài là một ca độc lập; không cộng dồn thay đổi của bài trước.

### Bài 1. Ba ảnh trống hoặc 0

**Đầu vào:** P0 không thay đổi. Có ba observation: X là U-0/COMPLETE không dữ liệu nghiệp vụ; Y là U-B/PRE không có dòng tại đích; Z là U-A/COMPLETE có A1+A2 và tổng 0. Tất cả request giả lập hoàn tất, đúng manifest.

**Đầu ra:** Ghi nhãn `NO_BUSINESS_DATA`, `ALLOWED_EMPTY` hoặc `ALLOWED_ROWS` cho X/Y/Z; số dòng được phép tại đích; cách diễn giải scalar. Thêm kết luận riêng về độ đầy đủ của dữ liệu B so với chuẩn 18:00. Không dùng một chữ PASS cho cả quyền và chất lượng.

### Bài 2. Tổng đúng nhưng ngoài quyền

**Đầu vào:** U-B/COMPLETE nhận A1, A2, B1, B2. Detail, drill và export giả lập đều mang bốn dòng; scalar ròng 120. Người lập biên bản nói “expected 120, actual 120 nên quyền đạt”.

**Đầu ra:** Tính expected/actual số dòng, số khóa ngoài scope, ròng của các dòng ngoài scope và tổng hai phía. Chỉ ra vì sao total không bắt được lỗi; viết một câu kết luận không chứa dữ liệu thật và nêu đúng owner cần phối hợp.

### Bài 3. UI trống sau lỗi

**Đầu vào:** U-0/P0/COMPLETE, nhưng requestState=ERROR. Các mảng được client để trống; scalar không được cung cấp. Không có observation hoàn tất mới. Một người đề xuất thay ERROR bằng COMPLETE vì “dù sao không có grant”.

**Đầu ra:** Nêu kết quả oracle, phần nào chưa chứng minh, bằng chứng cần bổ sung và hành động không được làm. Phân biệt với một ca object-denial được phê duyệt có expected riêng.

### Bài 4. Hai phép thử mới cùng total

**Đầu vào:** Từ candidate U-B đúng ở COMPLETE, dựng ca M đổi B1 từ 75 thành 80 và B2 từ 45 thành 40. Ca N chỉ thêm scalar net 0 cho U-0 đúng, không thêm detail hay nhóm. Đây là hai ca độc lập.

**Đầu ra:** Tính total M, số khóa/payload sai, expected result của verifier. Với N, giải thích vì sao 0 không tự làm thông tin trở thành hợp lệ và chỉ ra cổng cần bắt. Không thực hiện bất kỳ request thực nào.

### Bài 5. Đủ ca âm quyền, thiếu phục hồi dữ liệu

**Đầu vào:** U-0 ở L2_ONLY đáp ứng mọi bề mặt. U-A ở L2_ONLY có hai dòng ròng 0. U-B có grant B nhưng không có dòng đích. Chuẩn nguồn vẫn là 18:00 trong DT-06.

**Đầu ra:** Lập bảng ba persona và hai cổng quyền theo ảnh/độ đầy đủ dữ liệu. Tính thiếu bao nhiêu khóa toàn đích, tổng đích, tổng nguồn và chênh lệch theo B. Viết điều kiện trước khi có thể nghiệm thu COMPLETE; không viết lệnh nạp bù hoặc sửa hệ thống.

### Bài 6. Viết phiếu no-grant có giới hạn

**Đầu vào:** Oracle PASS cho 12 cặp, bắt đủ 18 ca âm; có expected P0 trên giấy. Chưa có runtime revision, identity context thực hay readback consumer thật. Bề mặt export thật chưa được chủ dữ liệu cho phép thử.

**Đầu ra:** Viết phiếu sáu đến tám dòng với scope, điều đã đạt, điều chưa kiểm, trạng thái phát hành, owner/bằng chứng cần bổ sung. Nêu một điều kiện khiến expected P0 không được tái dùng. Không đề xuất thêm grant, mở export hoặc dùng quản trị để thay persona.

<details>
<summary>Gợi ý tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** X=NO_BUSINESS_DATA, không có detail hoặc scalar nghiệp vụ được cung cấp; không mô tả như doanh thu 0. Y=ALLOWED_EMPTY, có grant B nhưng PRE không có B; scalar không cung cấp trong envelope lab, dữ liệu B HOLD vì thiếu B1/B2 tổng 120. Z=ALLOWED_ROWS, hai dòng A1/A2 và scalar 0 theo đúng đơn vị triệu VND; không được coi là tập rỗng. Cổng theo ảnh có thể phù hợp ở cả ba; chưa có SAP runtime nên không tuyên bố quyền thật đã đạt.

**Bài 2.** Expected U-B có 2 dòng/2 khóa B; actual 4 dòng/4 khóa. Hai khóa A1/A2 ngoài scope, ròng phần ngoài=120−120=0, nên expected/actual scalar đều 120. Key/scope/payload và drill giữ FAIL dù tổng đúng. Có thể ghi: “Candidate mô phỏng U-B nhận thêm hai khóa ngoài company B; giữ HOLD bảo vệ dữ liệu, chuyển chủ DAC/model và consumer xác minh đường cùng identity/policy.” Không cần gửi chi tiết ngoài quyền cho persona bị thử.

**Bài 3.** UNKNOWN_NOT_OBSERVED. Không có quan sát hoàn tất của bề mặt; các mảng trống có thể là giá trị mặc định sau lỗi. Giữ ERROR thật trong hồ sơ; cần bằng chứng request, identity, object/policy và coverage đúng lần quan sát trong phạm vi được phép. Không sửa log hay thay ERROR thành COMPLETE. Nếu một nhiệm vụ khác kiểm object-denial được duyệt, lỗi quyền có thể là kết quả dự kiến của chính nhiệm vụ đó; nó vẫn không thay ca không grant dòng này.

**Bài 4.** M vẫn total 120, hai khóa không mất/thừa nhưng payload amount sai 2; verifier trả FAIL_BUSINESS_PAYLOAD. N trả FAIL_SCALAR vì U-0 không có quyền nhận scalar nghiệp vụ trong hợp đồng; net 0 không phải lý do cho phép bề mặt cung cấp số tổng. Một scalar cố định do UI tự vẽ phải được nhận diện đúng là placeholder, không gắn nhãn như kết quả nguồn. Bài không suy rằng mọi SQL/client xử lý tập rỗng giống nhau.

**Bài 5.** U-0 đúng ca no-grant trong fixture; U-A có hai dòng, ròng 0 đúng ảnh; U-B có grant nhưng ALLOWED_EMPTY. Toàn đích L2_ONLY có 2 khóa, còn thiếu 2 B1/B2, total 0 trong khi nguồn 120. B thiếu 120, đích trừ nguồn=-120. Quyền theo ảnh không chữa chất lượng. Nghiệm thu COMPLETE cần bằng chứng ba dòng thiếu của PRE đã được xử lý đúng: A2 từ L2 cùng B1/B2 từ L3, tổng cộng 4 khóa riêng; A 0 / B 120, dương 240/âm −120/ròng 120 và không nhân khi đối chiếu cùng ảnh. Runtime/consumer và owner vẫn cần kiểm riêng.

**Bài 6.** Phiếu ví dụ: “DT-06/P0/COMPLETE, S1/0L/06-2026, cut 18:00 UTC+07. Oracle tổng hợp PASS 12 cặp, bắt 18 ca âm. U-0 không dữ liệu nghiệp vụ trên sáu bề mặt mô phỏng. Data fixture COMPLETE đủ 4 khóa, A 0 / B 120. SAP runtime, identity và readback consumer NOT_EXECUTED/NOT_VERIFIED. Export thật NOT_TESTED vì chưa có phạm vi duyệt. Giữ HOLD phát hành; chủ quyền/model và chủ consumer bổ sung bằng chứng được phép.” Nếu policy/identity mode hoặc audience thay đổi, lập expected phiên bản mới; không dùng P0 cũ. Không tự mở quyền hay export để lấp chỗ thiếu.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở đáp án. Các câu này kiểm cách suy luận và ranh giới bằng chứng, không yêu cầu tạo thêm request hay grant.

1. Vì sao “không tìm thấy hàng mang email này” chưa đủ chứng minh một identity không được cấp quyền bởi DAC đang có hiệu lực?
2. Trong bài, U-B/COMPLETE và U-AB/COMPLETE đều có tổng 120. Phép kiểm nào vẫn phân biệt được hai audience mà không cần thay số tiền?
3. Nếu U-0 không nhận dòng nhưng nhận scalar nghiệp vụ 0, vì sao không thể lấy giá trị 0 làm lý do ký PASS? Điều gì khác nếu 0 chỉ là placeholder của giao diện?
4. Một response mới được tạo từ ảnh PRE có thể đạt độ mới quan sát nhưng chưa đạt điều kiện nào? Ngược lại, COMPLETE với policy cũ thiếu bằng chứng gì?
5. Vì sao phép kiểm U-0 vẫn cần đối chứng có grant, thay vì chỉ kiểm U-0 ở một ảnh nguồn rỗng?
6. PASS_FIXTURE ở sáu bề mặt đã mô phỏng có chứng minh được tệp đã xuất trước đây, cache hoặc mọi client không còn dữ liệu ngoài quyền không?
7. Một lỗi quyền đối tượng đã được dự kiến có thể hợp lệ trong hồ sơ nào, và vì sao không tự thay ca no-row-grant của bài? Khi chưa đủ bằng chứng có cần tăng role để hoàn thành bài không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Cần đúng identifier hiệu lực, hình thức nhận diện và toàn bộ nguồn quyền trong phạm vi hợp đồng; email trên ảnh có thể không phải ID đang được đánh giá hoặc ảnh đã bị filter. Nếu chưa nối được policy với identity/runtime, giữ UNKNOWN; không tự mở rộng quyền để tìm. Nhánh chính chỉ mô phỏng user ID trực tiếp theo P0.

**Câu 2.** So tập khóa và company của từng persona, rồi payload/drill và nhóm theo đúng expected. U-B chỉ có B1/B2; U-AB còn A1/A2. Hai dòng A bù ròng 0 nên total 120 không phát hiện được việc U-B nhận thêm chúng.

**Câu 3.** Hợp đồng U-0 không cung cấp scalar nghiệp vụ nên cổng scalar vẫn FAIL dù giá trị bằng 0; con số không tự cấp quyền. Nếu là placeholder cố định, phải ghi rõ không phải kết quả nguồn và kiểm riêng việc không có dữ liệu nghiệp vụ đằng sau. Không gán marker null hoặc số 0 của lab thành phản hồi mặc định của SAP.

**Câu 4.** Mới quan sát không đồng nghĩa dữ liệu đủ: PRE vẫn thiếu A2/B1/B2 so với cut 18:00. COMPLETE có đủ bốn khóa nhưng policy cũ chưa chứng minh quyền hiện hành. Cần giữ riêng source/data cut, observedAt và policyCut, không lấy một timestamp thay mọi cổng.

**Câu 5.** Nguồn rỗng làm cả người có grant và không grant đều dễ trông giống nhau. U-B PRE có grant nhưng thiếu dòng tại đích; U-A COMPLETE có hai dòng ròng 0. Các đối chứng cùng P0 khiến bộ kiểm phải phân biệt nguyên nhân, thay vì coi mọi màn trống là thành công quyền.

**Câu 6.** Không. Oracle chỉ phủ các trường và ca trong envelope tổng hợp; không thực thi SAP hay mô hình hóa mọi cache, hiện vật cũ và consumer. Lưu giới hạn này cùng kết quả; một phạm vi khác cần hợp đồng và bằng chứng được phép riêng, không tự xuất hay dò đường mới để thử.

**Câu 7.** Lỗi quyền đối tượng có thể là kết quả đúng của ca object-denial có expected riêng đã được duyệt. Ca hiện tại cố ý tách việc mở đường đọc khỏi thiếu grant dòng, nên lỗi đó không chứng minh được các bề mặt no-row-grant. Giữ UNKNOWN/HOLD và chuyển owner; không tăng role hoặc thêm grant để lấp bằng chứng thiếu.

</details>

## Checklist nghiệm thu

- [ ] Đúng bài toán no-row-grant, không dùng lỗi đăng nhập hoặc quyền object thay thế.
- [ ] P0 và identifier mode trực tiếp được xác nhận là giả định của fixture, không suy sang mọi DAC.
- [ ] Giữ DT-06 đúng tháng, sổ, UTC+07, đơn vị triệu VND và dấu đảo có sẵn.
- [ ] PRE/L2_ONLY/COMPLETE có manifest riêng; giữ nguyên lịch sử thiếu dữ liệu.
- [ ] U-0 không nhận detail, nhóm, scalar, drill, export mô phỏng hoặc value help nghiệp vụ.
- [ ] U-B PRE có grant nhưng đích rỗng; U-A COMPLETE có hai dòng ròng 0; không gộp hai ca.
- [ ] So full key, scope và payload trước total; U-B nhận thêm A vẫn bị phát hiện dù total 120.
- [ ] Request lỗi, context sai/cũ hoặc coverage thiếu giữ UNKNOWN, không điền 0 hay `[]` thay bằng chứng.
- [ ] Kết luận quyền theo ảnh, độ đầy đủ dữ liệu và runtime/consumer được tách riêng.
- [ ] Không giả lập log thành bằng chứng thật, không thu secret hoặc dữ liệu ngoài audience.
- [ ] Không cấp quyền tạm, đổi role, bật export, kết nối hoặc deploy để hoàn thành bài.
- [ ] Người phê duyệt, owner ngoại lệ và điều kiện kiểm lại được ghi đúng phạm vi.

Một ca âm mạnh không chỉ nói “không thấy”. Nó chỉ rõ **ai không được nhận dữ liệu nào, qua bề mặt nào, tại policy và mốc dữ liệu nào**, đồng thời giải thích vì sao rỗng vì thiếu nguồn và ròng 0 vì bù trừ không phải cùng kết luận. Oracle giúp tự kiểm lý luận này; nghiệm thu thực tế vẫn cần đúng quyền, đúng đường consumer và bằng chứng quan sát được phép.

## Tài liệu tham khảo

Các nguồn SAP chính thức sau được mở và đối chiếu ngày **17/12/2026**. Fixture DT-06, envelope, các nhãn PASS/HOLD/UNKNOWN, ngưỡng và oracle là thiết kế học tập; không phải schema API, dữ liệu mẫu hoặc quy trình bảo đảm tự động do SAP cung cấp. Khi áp dụng, chọn đúng release, storage type, DAC structure và consumer. Bài không sử dụng nội dung hướng dẫn như sự cho phép thao tác trên một tenant thật.

1. [Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md): identifier/criteria và trường hợp không có ID liên kết trong permissions entity.
2. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): bảo vệ mức dòng và ranh giới space/consumer cần xác minh.
3. [Apply a Data Access Control to a Graphical or SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/apply-a-data-access-control-to-a-graphical-or-sql-view-8f79fc8.md): mapping criterion, DAC trực tiếp và qua dependency, không thay kiểm runtime.
4. [Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md): phân biệt role/privilege chức năng với quyền dữ liệu của tình huống.
5. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): preview/node, phạm vi hiển thị và công cụ review theo người dùng.
6. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): totals, filters, variables, zero suppression và điều kiện export.
7. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): bản thiết kế khác bản runtime đang phục vụ.
