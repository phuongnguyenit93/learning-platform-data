# Đường găng giữa cấu hình, tích hợp, dữ liệu và đào tạo

## 1. Vì sao phải nhìn đường găng xuyên các luồng công việc?

Trong triển khai ERP, cấu hình phân hệ, xây dựng tích hợp, chuẩn bị dữ liệu và đào tạo thường được giao cho các nhóm khác nhau. Mỗi nhóm có kế hoạch riêng, nhưng kết quả của nhóm này lại là đầu vào của nhóm khác. Cấu hình chưa ổn định khiến nhóm tích hợp phải sửa mapping; dữ liệu chưa sạch khiến mock migration và UAT không thể tin cậy; hệ thống chưa đủ hoàn chỉnh khiến tài liệu đào tạo nhanh chóng lỗi thời. Một nhóm có thể báo “đã hoàn thành 90%” nhưng dự án vẫn không thể chuyển sang bước tiếp theo.

**Đường găng (critical path)** là chuỗi công việc phụ thuộc nhau quyết định thời gian hoàn thành sớm nhất của một dự án hoặc một mốc triển khai. Nếu một hoạt động trên đường găng trễ mà không có biện pháp rút ngắn hoặc thay đổi logic, ngày hoàn thành dự án thường trễ tương ứng. Hoạt động không nằm trên đường găng vẫn có thể quan trọng; nó có **độ dự trữ thời gian (float/slack)** nhất định, nhưng nếu dùng hết phần dự trữ đó, nó có thể trở thành đường găng mới.

Trong phạm vi **ERP_IMPLEMENTATION** — từ lựa chọn giải pháp, khảo sát fit-gap, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu đến kiểm thử liên phòng ban, chuyển đổi, nghiệm thu và hỗ trợ vận hành — đường găng phải nối các luồng công việc thành một kế hoạch thống nhất. Mục tiêu là biết:

- Công việc nào phải xong trước khi công việc khác bắt đầu hoặc được nghiệm thu?
- Đầu vào và tiêu chí hoàn thành của từng công việc là gì?
- Nhánh cấu hình, tích hợp, dữ liệu và đào tạo đang chờ nhau ở điểm nào?
- Hoạt động nào có float, hoạt động nào đang quyết định ngày go-live?
- Khi một phụ thuộc trễ, cần điều phối nguồn lực, giảm phạm vi hay thay đổi ngày chuyển đổi?

### Kết quả học tập

Sau bài học, người học có thể lập mạng phụ thuộc giữa cấu hình, tích hợp, dữ liệu và đào tạo; phân biệt đường găng với danh sách việc ưu tiên; tính ES, EF, LS, LF và float cho một kế hoạch đơn giản; phát hiện nút thắt và nguy cơ chuyển đường găng; quản lý thay đổi có kiểm soát; và sử dụng readiness gate để quyết định go/no-go.

## 2. Phân biệt đường găng, mốc quan trọng và công việc ưu tiên

Ba khái niệm thường bị dùng lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Critical path** | Chuỗi công việc có tổng thời lượng dài nhất theo quan hệ phụ thuộc, quyết định thời điểm hoàn thành sớm nhất | Blueprint → cấu hình → mock migration → SIT → UAT → đào tạo cuối → cutover. |
| **Milestone** | Sự kiện/mốc kiểm soát có ngày mục tiêu, thường không có thời lượng | Blueprint được ký; UAT sign-off; go-live approval. |
| **Priority** | Mức độ cần chú ý hoặc giá trị của một công việc | Sửa lỗi phân quyền có thể ưu tiên rất cao dù không nằm trên critical path tại thời điểm đó. |

Đường găng không phải danh sách công việc đắt tiền, phức tạp hoặc có nhiều người tham gia nhất. Một tác vụ dữ liệu chỉ mất một ngày nhưng chờ chủ dữ liệu phê duyệt hai tuần có thể gây trễ hơn việc cấu hình kéo dài mười ngày. Khi lập kế hoạch, phải mô hình hóa cả **thời gian thực hiện, thời gian chờ, lịch nguồn lực, phê duyệt và phụ thuộc bên ngoài**.

Đường găng cũng không cố định mãi. Sau mỗi lần cập nhật, một nhánh có float thấp có thể trở thành đường găng khi bị trễ. Vì vậy, PM cần xem lại mạng phụ thuộc và dự báo hoàn thành định kỳ, đặc biệt sau khi đổi phạm vi, lịch cung cấp dữ liệu, API, người chủ chốt hoặc phương án triển khai.

## 3. Các loại phụ thuộc trong kế hoạch ERP

### 3.1. Quan hệ logic giữa các hoạt động

| Quan hệ | Diễn giải | Ví dụ |
|---|---|---|
| **Finish-to-Start (FS)** | Công việc sau chỉ bắt đầu khi công việc trước hoàn thành | Phê duyệt mapping trước khi chạy mock migration chính thức. |
| **Start-to-Start (SS)** | Công việc sau có thể bắt đầu khi công việc trước bắt đầu, có thể có độ trễ | Soạn tài liệu đào tạo bắt đầu khi cấu hình đã đủ ổn định để xem luồng. |
| **Finish-to-Finish (FF)** | Công việc sau chỉ hoàn tất khi công việc trước hoàn tất | Hoàn thiện runbook cùng lúc kết thúc kiểm thử cutover. |
| **Start-to-Finish (SF)** | Công việc sau chỉ hoàn tất khi công việc trước bắt đầu; hiếm gặp | Chuyển từ đội trực cũ sang đội trực mới khi ca trực mới chính thức nhận nhiệm vụ. |

Trong kế hoạch ERP, FS thường là quan hệ dễ quản lý và giải thích nhất. SS/FF hữu ích khi thật sự có thể làm song song, nhưng phải ghi rõ điều kiện bắt đầu và phần công việc được phép dùng đầu ra tạm. Không tạo quan hệ song song chỉ để lịch trông ngắn hơn nếu đầu vào chưa đủ ổn định.

### 3.2. Bốn nhánh công việc chính và điểm hội tụ

**Cấu hình ERP**

- Phụ thuộc: blueprint, quyết định fit-gap, cấu trúc tổ chức, dữ liệu chủ, role matrix, quy tắc kế toán.
- Đầu ra: cấu hình có phiên bản, workflow, vai trò, tham số, báo cáo và tài liệu thiết kế.
- Điểm hội tụ: môi trường kiểm thử đủ ổn định cho tích hợp, migration, SIT/UAT và đào tạo.

**Tích hợp hệ thống**

- Phụ thuộc: interface catalog, API/spec, sandbox, danh mục mã, mapping, xác thực và quyền truy cập.
- Đầu ra: interface contract, connector/API, retry và chống ghi trùng, log, cảnh báo, đối soát.
- Điểm hội tụ: luồng liên hệ thống chạy đầu-cuối trong SIT và có phương án xử lý khi lỗi.

**Dữ liệu và migration**

- Phụ thuộc: chủ dữ liệu, quyền trích xuất, profiling, quy tắc làm sạch, mapping và cấu trúc đích.
- Đầu ra: dữ liệu sạch, script/ETL, kết quả mock migration, biên bản đối soát số lượng/giá trị và danh sách ngoại lệ.
- Điểm hội tụ: dữ liệu kiểm thử đáng tin cho SIT/UAT; tồn đầu và giao dịch mở sẵn sàng cho cutover.

**Đào tạo và quản trị thay đổi**

- Phụ thuộc: quy trình to-be, role, cấu hình đủ ổn định, dữ liệu mẫu, môi trường đào tạo và kịch bản theo vai trò.
- Đầu ra: tài liệu, người dùng chủ chốt, lịch lớp, kết quả tham gia/đánh giá và hỗ trợ sau đào tạo.
- Điểm hội tụ: người dùng có khả năng thực hiện UAT và vận hành quy trình mới sau go-live.

### 3.3. Các phụ thuộc xuyên nhánh cần làm rõ

| Từ | Đến | Đầu vào cần có | Nếu thiếu |
|---|---|---|---|
| Blueprint đã duyệt | Cấu hình | Quy trình, gap decision, vai trò, quy tắc | Cấu hình dựa trên giả định, dễ làm lại. |
| Blueprint + API spec | Tích hợp | Endpoint, schema, quota, auth, sandbox | Connector không thể kiểm thử đúng. |
| Data profiling + mapping | Migration | Chủ dữ liệu ký quy tắc và xử lý bản ghi lỗi | Mock load lặp lại, UAT sai dữ liệu. |
| Cấu hình ổn định + dữ liệu thử | SIT | Luồng giao dịch, role, master data | Chỉ test từng phần, không chứng minh đầu-cuối. |
| SIT đạt + quy trình to-be | Đào tạo người dùng chủ chốt | Môi trường và tài liệu gần bản phát hành | Học sai thao tác hoặc phải đào tạo lại. |
| Đào tạo key user + SIT đạt | UAT | Kịch bản, người có quyền xác nhận, dữ liệu đại diện | UAT chậm hoặc kết quả thiếu tin cậy. |
| UAT sign-off + mock cutover | Cutover readiness | Lỗi tồn, đối soát, runbook, người trực | Không đủ cơ sở go/no-go. |

**Đào tạo không nhất thiết phải đợi toàn bộ dự án hoàn thành.** Có thể soạn khung tài liệu, xác định nhóm người học và chuẩn bị dữ liệu giả lập sớm. Tuy nhiên, nội dung thao tác cuối cùng phải dựa trên quy trình và cấu hình đã đủ ổn định; cần có kiểm soát phiên bản tài liệu khi cấu hình thay đổi.

## 4. Lập mạng phụ thuộc trước khi tính đường găng

Đừng bắt đầu bằng việc gán ngày hoàn thành cho từng phòng ban. Hãy xác định hoạt động, đầu ra, thời lượng, người chịu trách nhiệm và quan hệ phụ thuộc.

### 4.1. Phân rã công việc (WBS)

Một gói công việc đủ tốt cần có:

1. **Mã hoạt động duy nhất** để nối với WBS, gap, SOW, risk và test case.
2. **Đầu ra kiểm chứng được**, không chỉ tên động từ như “làm tích hợp”.
3. **Điều kiện bắt đầu và hoàn thành**, gồm ai phê duyệt, môi trường/dữ liệu nào phải sẵn sàng.
4. **Thời lượng và nguồn lực**, phân biệt ngày công với ngày lịch và thời gian chờ.
5. **Quan hệ phụ thuộc**, ghi hoạt động tiền nhiệm và kiểu quan hệ.
6. **Giả định và rủi ro**, nhất là đầu vào từ nhà cung cấp, chủ dữ liệu và hệ thống bên thứ ba.

Ví dụ, “migration hoàn thành” nên tách thành profiling, làm sạch, mapping, build ETL, mock run, sửa lỗi, mock run cuối, đối soát và ký xác nhận. Nếu gom thành một dòng 10 ngày, PM không nhìn thấy việc nào đang chờ chủ dữ liệu hoặc môi trường đích.

### 4.2. Mẫu activity register

| ID | Hoạt động | Đầu ra | Owner | Thời lượng ước tính | Tiền nhiệm |
|---|---|---|---|---:|---|
| CFG-01 | Cấu hình ERP lõi | Cấu hình và workflow theo blueprint | Trưởng nhóm ERP | 8 ngày | Blueprint, môi trường |
| INT-01 | Xây luồng CRM–ERP | API, mapping, retry, log và tài liệu | Trưởng tích hợp | 10 ngày | Blueprint, API spec |
| DAT-01 | Làm sạch và mapping dữ liệu | Mapping được chủ dữ liệu ký | Chủ dữ liệu + data lead | 7 ngày | Data profiling, quyền nguồn |
| DAT-02 | Build migration và mock load | Log nạp thử, báo cáo lỗi | Data lead | 5 ngày | CFG-01, DAT-01 |
| TST-01 | SIT liên phòng ban | Kết quả test đầu-cuối, defect log | Test lead | 5 ngày | CFG-01, INT-01, DAT-02 |
| TRN-01 | Đào tạo key user | Key user được hướng dẫn trên bản ổn định | Change lead | 3 ngày | TST-01, tài liệu đào tạo |

Các thời lượng là ví dụ để học phương pháp; dự án thật phải ước lượng bằng khối lượng, độ phức tạp, lịch làm việc và năng lực nguồn lực. Cần tránh dùng **ngày công** thay cho **thời lượng lịch**: 10 ngày công của hai người có thể không bằng 5 ngày lịch nếu công việc có phụ thuộc hoặc chỉ một người có chuyên môn cần thiết.

### 4.3. Vẽ quan hệ và điểm hội tụ

```mermaid
flowchart TD
    A[Blueprint được duyệt] --> B[Cấu hình ERP]
    A --> C[Thiết kế và xây tích hợp]
    A --> D[Làm sạch và mapping dữ liệu]
    B --> E[Build migration và mock load]
    D --> E
    B --> F[SIT liên phòng ban]
    C --> F
    E --> F
    A --> G[Chuẩn bị tài liệu và kế hoạch đào tạo]
    F --> H[Đào tạo key user trên bản ổn định]
    G --> H
    H --> I[UAT]
    I --> J[Đào tạo người dùng cuối]
    J --> K[Diễn tập cutover]
    K --> L[Go-live readiness và cutover]
```

Sơ đồ là mô hình đơn giản hóa. Một số công việc có thể chạy song song với điều kiện được ghi rõ, ví dụ xây connector khi cấu hình ERP đang hoàn thiện nếu API contract đã ổn định; hoặc chuẩn bị tài liệu khi thiết kế đã được duyệt. Nhưng SIT đầu-cuối cần các thành phần tích hợp, cấu hình và dữ liệu đại diện cùng sẵn sàng.

## 5. Tính critical path bằng CPM

**Critical Path Method (CPM)** xác định thời điểm sớm nhất và muộn nhất mà mỗi hoạt động có thể bắt đầu/kết thúc mà không làm trễ ngày hoàn thành dự án. Với mô hình đơn giản, giả định thời lượng xác định và quan hệ FS:

- **ES (Early Start):** thời điểm bắt đầu sớm nhất.
- **EF (Early Finish):** thời điểm kết thúc sớm nhất, `EF = ES + Duration`.
- **LS (Late Start):** thời điểm bắt đầu muộn nhất mà không làm trễ dự án.
- **LF (Late Finish):** thời điểm kết thúc muộn nhất.
- **Total Float:** độ dự trữ toàn phần, `Float = LS − ES = LF − EF`.

### 5.1. Ví dụ CPM cho kế hoạch ERP

Giả định một dự án triển khai một pháp nhân, hai kho và các luồng O2C/P2P cốt lõi. Ngày được tính theo **ngày làm việc**, bắt đầu tại mốc 0; chưa tính ngày nghỉ, phê duyệt ngoài lịch, phân bổ lại nguồn lực hoặc rủi ro phát sinh.

| ID | Hoạt động | Thời lượng (ngày) | Tiền nhiệm |
|---|---|---:|---|
| A | Chốt blueprint và quyết định gap trong phạm vi | 5 | — |
| B | Cấu hình ERP lõi và workflow | 8 | A |
| C | Xây tích hợp và xử lý lỗi | 10 | A |
| D | Làm sạch, mapping và phê duyệt dữ liệu | 7 | A |
| E | Build migration và mock load | 5 | B, D |
| F | SIT tích hợp và đối soát đầu-cuối | 5 | B, C, E |
| G | Chuẩn bị tài liệu và kế hoạch đào tạo | 4 | A |
| H | Đào tạo key user trên bản ổn định | 3 | F, G |
| I | UAT liên phòng ban và ký kết quả | 5 | H |
| J | Đào tạo người dùng cuối | 4 | I |
| K | Diễn tập cutover và khắc phục điểm còn lại | 3 | J |
| L | Readiness gate và cutover/go-live | 2 | K |

### 5.2. Forward pass: tính ES và EF

Đi từ đầu dự án tới cuối. Nếu có nhiều tiền nhiệm, ES của hoạt động sau bằng **EF lớn nhất** của các tiền nhiệm (với quan hệ FS không có lag).

Ví dụ:

- A: ES = 0; EF = 0 + 5 = 5.
- B: bắt đầu sau A, ES = 5; EF = 5 + 8 = 13.
- E phải chờ cả B (EF = 13) và D (EF = 12), nên ES = max(13, 12) = 13; EF = 18.
- F chờ B, C và E; ES = max(13, 15, 18) = 18; EF = 23.
- H chờ F và G; ES = max(23, 9) = 23; EF = 26.

### 5.3. Backward pass: tính LS và LF

Đi ngược từ ngày hoàn thành sớm nhất của dự án. Với hoạt động có nhiều công việc kế tiếp, LF bằng **LS nhỏ nhất** của các hoạt động kế tiếp.

- L: LF = 40; LS = 40 − 2 = 38.
- K: LF = LS của L = 38; LS = 38 − 3 = 35.
- J: LF = 35; LS = 35 − 4 = 31.
- F phải hoàn thành trước H bắt đầu ở ngày 23, nên LF = 23; LS = 18.
- E phải hoàn thành trước F bắt đầu ở ngày 18, nên LF = 18; LS = 13.

### 5.4. Bảng kết quả CPM

| ID | Duration | ES | EF | LS | LF | Total Float |
|---|---:|---:|---:|---:|---:|---:|
| A | 5 | 0 | 5 | 0 | 5 | 0 |
| B | 8 | 5 | 13 | 5 | 13 | 0 |
| C | 10 | 5 | 15 | 8 | 18 | 3 |
| D | 7 | 5 | 12 | 6 | 13 | 1 |
| E | 5 | 13 | 18 | 13 | 18 | 0 |
| F | 5 | 18 | 23 | 18 | 23 | 0 |
| G | 4 | 5 | 9 | 19 | 23 | 14 |
| H | 3 | 23 | 26 | 23 | 26 | 0 |
| I | 5 | 26 | 31 | 26 | 31 | 0 |
| J | 4 | 31 | 35 | 31 | 35 | 0 |
| K | 3 | 35 | 38 | 35 | 38 | 0 |
| L | 2 | 38 | 40 | 38 | 40 | 0 |

**Đường găng minh họa:** A → B → E → F → H → I → J → K → L = 40 ngày làm việc.

Nhánh C có float 3 ngày; nhánh D có float 1 ngày; nhánh G có float 14 ngày. Điều này **không có nghĩa tích hợp hoặc dữ liệu ít quan trọng**. Nếu C trễ hơn ba ngày so với kế hoạch sớm, nó có thể đẩy F; nếu D trễ hơn một ngày, nó có thể đẩy E. PM cần bảo vệ phần dự trữ nhỏ trước khi nó biến thành trễ đường găng.

Kết quả 40 ngày chỉ đúng với giả định mạng, thời lượng và lịch đã cho. Khi đưa vào công cụ lập lịch, cần kiểm tra lịch làm việc, ngày nghỉ, lag/lead, nguồn lực dùng chung, phê duyệt và các ràng buộc ngày cố định. Một hoạt động có thể có **free float** (không làm trễ hoạt động kế tiếp trực tiếp) khác với total float; cần dùng đúng loại float khi điều phối.

## 6. Vì sao cấu hình, tích hợp, dữ liệu và đào tạo thường trở thành nút thắt?

### 6.1. Cấu hình ERP: blueprint và quyết định gap là tiền đề

Cấu hình thường bắt đầu sau khi quy trình và gap đã được duyệt đủ mức. Nếu các phòng ban vẫn tranh luận cách duyệt đơn, cách ghi nhận hàng nhận chưa hóa đơn hoặc quyền điều chỉnh tồn, nhóm cấu hình có thể phải làm lại workflow, role và báo cáo. Các thay đổi này kéo theo regression test, tài liệu đào tạo và kịch bản UAT.

**Kiểm soát tiến độ:**

- Theo dõi số gap Critical/High còn Decision pending, không chỉ phần trăm cấu hình hoàn tất.
- Gắn mỗi cấu hình trọng yếu với blueprint version, owner và người phê duyệt.
- Tách cấu hình mẫu/PoC khỏi cấu hình baseline; không đưa giả định chưa duyệt vào môi trường chính.
- Có tiêu chí “configuration ready for integration/SIT”: tham số, role, master data thử và workflow đã được xác nhận.

### 6.2. Tích hợp: API và đầu vào từ đối tác ngoài có thể chi phối lịch

Nhóm tích hợp thường chờ API spec, sandbox, tài khoản dịch vụ, quota, chứng chỉ, IP allowlist và mẫu dữ liệu. Việc viết code có thể nhanh hơn thời gian chờ đối tác cấp môi trường. Khi API thay đổi schema, nhóm có thể phải sửa mapping và chạy lại SIT.

**Kiểm soát tiến độ:**

- Chốt interface catalog và hợp đồng dữ liệu trước khi ước lượng chi tiết.
- Đặt mốc cấp sandbox, API spec và tài khoản như milestone có owner phía cung cấp.
- Dùng mock service để phát triển sớm khi hợp đồng giao diện đủ ổn định; ghi rõ phần chưa xác minh.
- Thử timeout, retry, gửi trùng, dữ liệu sai và đối soát; không chỉ thử happy path.
- Theo dõi số interface sẵn sàng SIT, tỷ lệ thông điệp lỗi, tuổi queue và thời gian khắc phục.

### 6.3. Dữ liệu: chủ dữ liệu và chất lượng nguồn quyết định độ dài mock migration

Data profiling có thể phát hiện trùng mã, thiếu khóa, sai đơn vị tính, số dư không khớp hoặc giao dịch mở thiếu trạng thái. Nhóm kỹ thuật không thể tự quyết định hai khách hàng là một, mã tài khoản nào đúng hoặc công nợ nào phải chuyển nếu chủ dữ liệu chưa phê duyệt.

**Kiểm soát tiến độ:**

- Bắt đầu profiling ngay khi được cấp dữ liệu và quyền hợp lệ, không đợi cấu hình hoàn tất.
- Chia dữ liệu theo đối tượng: khách hàng, nhà cung cấp, vật tư, tài khoản, tồn kho, công nợ và giao dịch mở.
- Ghi owner cho từng nhóm lỗi và thời hạn làm sạch; đo số bản ghi lỗi còn lại theo mức trọng yếu.
- Chạy mock migration nhiều vòng, đo thời gian chạy và đối soát số lượng **lẫn giá trị**.
- Chốt cửa sổ đóng băng dữ liệu, delta load và trách nhiệm ký số dư trước cutover.

### 6.4. Đào tạo: phải đúng phiên bản và đúng vai trò

Đào tạo quá sớm trên cấu hình thay đổi liên tục khiến người dùng học sai. Đào tạo quá muộn khiến người dùng không đủ thời gian thực hành trước UAT/go-live. Tài liệu chung cho tất cả nhân viên thường bỏ qua khác biệt giữa người tạo, người duyệt, nhân viên kho và kế toán.

**Kiểm soát tiến độ:**

- Chuẩn bị ma trận đối tượng học và nội dung theo vai trò ngay sau blueprint.
- Soạn khung tài liệu sớm, nhưng xác nhận thao tác trên cấu hình release candidate.
- Đào tạo key user trước UAT; dùng họ làm người hỗ trợ tại đơn vị.
- Đào tạo người dùng cuối sau khi quy trình và quyền đã ổn định; có bài kiểm tra thao tác trọng yếu.
- Quản lý phiên bản tài liệu, danh sách tham gia, kết quả thực hành và kế hoạch đào tạo bù.

## 7. Nút thắt thường không nằm trong một nhóm

| Triệu chứng | Nguyên nhân liên nhánh có thể gặp | Cách kiểm chứng |
|---|---|---|
| SIT chưa bắt đầu dù cấu hình gần xong | Chưa có dữ liệu mẫu sạch hoặc API chưa có sandbox | Kiểm tra readiness checklist từng interface, master data và quyền. |
| Mock migration chạy được nhưng UAT sai | Mapping chưa được chủ dữ liệu ký, test dùng dữ liệu giả quá đơn giản | Đối chiếu mapping version, nguồn mẫu và biên bản phê duyệt. |
| Đào tạo phải tổ chức lại | Workflow/role thay đổi sau lớp học | So phiên bản tài liệu với cấu hình hiện hành và change log. |
| UAT liên tục bị hoãn | Key user vừa đào tạo vừa bận vận hành; môi trường không ổn định | Kiểm tra resource calendar, defect blocker, môi trường và dữ liệu. |
| Cutover rehearsal thất bại | Delta load, giao dịch đang mở hoặc thời gian đối soát bị đánh giá thấp | So thời gian thực tế từng bước, volume, log và số dư cuối. |
| Go-live vẫn chưa sẵn sàng dù tất cả nhóm báo xanh | Các nhóm dùng tiêu chí “hoàn thành” khác nhau | Dùng readiness gate chung và evidence có người ký. |

**Bài học:** phần trăm hoàn thành của từng workstream không cộng lại thành phần trăm sẵn sàng go-live. Các điều kiện đầu-cuối phải cùng đạt; một điểm thiếu trong luồng dữ liệu hoặc quyền có thể chặn toàn bộ giao dịch dù nhiều hạng mục khác đã xong.

## 8. Quản lý float và bảo vệ đường găng

Float là phần thời gian một hoạt động có thể trễ mà không làm trễ ngày hoàn thành theo mạng hiện tại. Nó là **nguồn dự trữ của lịch**, không phải thời gian rảnh để mặc nhiên sử dụng.

| Hoạt động trong ví dụ | Float | Cách quản lý |
|---|---:|---|
| Tích hợp C | 3 ngày | Theo dõi API/sandbox hằng ngày; dùng mock service và khóa schema sớm. |
| Dữ liệu D | 1 ngày | Cần escalation sớm nếu chủ dữ liệu chưa duyệt mapping; không để hết float mới báo. |
| Chuẩn bị đào tạo G | 14 ngày | Có thể hoàn thiện tài liệu khung sớm; vẫn phải rà phiên bản trước lớp cuối. |
| Cấu hình B / migration E / SIT F | 0 ngày | Ưu tiên nguồn lực, kiểm soát thay đổi, xử lý blocker ngay. |

### Các biện pháp điều hành

1. **Theo dõi float consumption:** báo cáo float còn lại và xu hướng, không chỉ ngày hoàn thành dự kiến.
2. **Đặt cảnh báo trước khi hết float:** ví dụ khi D đã tiêu thụ 50% float mà mapping vẫn chưa được duyệt, đưa lên PM/steering.
3. **Bảo vệ nguồn lực khan hiếm:** chuyên gia cấu hình tài chính, kiến trúc tích hợp, chủ dữ liệu và key user thường bị nhiều luồng cùng sử dụng.
4. **Chốt đầu vào theo mốc:** API, dữ liệu, role và quyết định gap có ngày cần và người giao/nhận.
5. **Quản lý thay đổi:** thay blueprint hoặc mapping phải phân tích tác động tới các hoạt động kế tiếp, không chỉ ước lượng phần code.
6. **Giữ đệm ở cấp dự án khi cần:** buffer nên được quản lý tập trung theo rủi ro và độ bất định, không cộng thêm tùy tiện vào từng hoạt động làm mất tính minh bạch.

### Khi nào cần rút ngắn lịch?

**Fast tracking** là thực hiện song song những phần trước đây làm tuần tự; **crashing** là tăng nguồn lực/chi phí để rút ngắn một hoạt động nếu công việc có thể chia hoặc xử lý nhanh hơn. Cả hai đều có rủi ro:

- Fast tracking có thể làm lại nếu đầu vào chưa ổn định; ví dụ build tích hợp khi API contract chưa chốt.
- Crashing có thể không rút được thời lượng nếu công việc phụ thuộc chuyên gia duy nhất hoặc cần phê duyệt của một người.
- Tăng người vào cuối dự án có thể tăng chi phí điều phối, onboarding và lỗi giao tiếp.

Trước khi rút lịch, xác định **hoạt động găng nào thực sự có thể rút**, số ngày có thể giảm, chi phí tăng, chất lượng bị ảnh hưởng và test bù. Không rút thời gian đối soát số dư hoặc kiểm thử quyền chỉ để giữ ngày go-live.

## 9. Lập kế hoạch đào tạo song hành với cấu hình và kiểm thử

Đào tạo có nhiều lớp, không phải một hoạt động duy nhất:

| Giai đoạn | Công việc đào tạo | Điều kiện phụ thuộc |
|---|---|---|
| Sau blueprint | Phân nhóm người học, ma trận kỹ năng, kế hoạch train-the-trainer | Quy trình và vai trò to-be được duyệt |
| Trong cấu hình | Soạn tài liệu khung, video hướng dẫn, dữ liệu minh họa | Cấu hình đủ ổn định cho từng phần |
| Trước UAT | Đào tạo key user và người kiểm thử | Bản tích hợp đủ ổn định, tài khoản và dữ liệu UAT sẵn sàng |
| Sau UAT, trước go-live | Đào tạo người dùng cuối theo ca/địa điểm/vai trò | Lỗi blocker được xử lý, quy trình và role release candidate |
| Hypercare | Hướng dẫn tại chỗ, FAQ, lớp bổ sung, theo dõi thao tác | Ticket, phản hồi và báo cáo sử dụng thực tế |

Đào tạo người dùng cuối không nên chỉ đo bằng số người tham gia. Có thể đo tỷ lệ hoàn thành học, tỷ lệ thực hiện đúng kịch bản trọng yếu, số lỗi thao tác trong hypercare và thời gian để người dùng xử lý giao dịch độc lập. Với vai trò phê duyệt, cần kiểm tra cả khả năng nhận diện ngoại lệ và từ chối giao dịch sai quyền.

Nếu đào tạo phải diễn ra trước khi mọi chức năng hoàn tất, chia tài liệu thành **phần ổn định** và **phần thay đổi**, ghi rõ phiên bản, nội dung chưa áp dụng và ngày học bù. Mọi thay đổi workflow sau lớp học phải được đánh giá xem có cần đào tạo lại hay chỉ cần thông báo ngắn.

## 10. Tích hợp và dữ liệu: lập mốc theo đầu ra có thể kiểm chứng

### 10.1. Mốc tích hợp

| Milestone | Bằng chứng đạt |
|---|---|
| Interface design approved | Source/target, schema, mapping, volume, auth, error/retry và owner được duyệt |
| Environment ready | Sandbox/endpoint, credential, network route và quyền gọi được thử |
| Build complete | Connector/logic có phiên bản, log, unit test, tài liệu |
| SIT ready | Có dữ liệu đại diện, role, cấu hình và hệ thống nguồn/đích ổn định |
| SIT passed | Happy path, negative path, timeout, retry, duplicate, reconciliation đạt tiêu chí |
| Production readiness | Monitoring, alert, runbook, owner vận hành và cách replay được bàn giao |

### 10.2. Mốc dữ liệu

| Milestone | Bằng chứng đạt |
|---|---|
| Source profiling complete | Số lượng bản ghi, thiếu/trùng/sai định dạng và ngoại lệ được báo cáo |
| Mapping approved | Chủ dữ liệu và chủ quy trình ký mapping, quy tắc transform |
| Mock migration 1 | Log nạp, danh sách lỗi và thời gian xử lý được đo |
| Mock migration final | Kịch bản delta, volume đại diện, số dư và khóa tham chiếu đối soát |
| Cutover data ready | Tồn đầu, công nợ, giao dịch mở, dữ liệu lô/serial và ngoại lệ có người ký |

Một mốc “data ready” không thể chỉ dựa vào số dòng nạp thành công. Ví dụ, 99,9% bản ghi đúng vẫn có thể chứa một số dư công nợ trọng yếu hoặc mã vật tư gây sai định giá. Cần xem **giá trị, loại dữ liệu, mức rủi ro và ngoại lệ**, không chỉ tỷ lệ tổng.

## 11. Từ kế hoạch đường găng tới rollout theo đợt

Với nhiều pháp nhân hoặc địa điểm, rollout có thể dùng **big bang** (chuyển cùng lúc), **pilot rồi mở rộng**, hoặc **theo module/pháp nhân/khu vực**. Mỗi phương án làm thay đổi mạng phụ thuộc:

- **Big bang:** nhiều nhánh cùng hội tụ vào một cửa sổ cutover; rehearsal, đối soát tổng thể, hỗ trợ và khả năng quay lui rất quan trọng. Rủi ro tập trung cao.
- **Pilot:** cần hoàn thành cấu hình và tích hợp cho nhóm pilot, sau đó thu bài học và sửa trước khi mở rộng. Phải xác định dữ liệu/mã dùng chung và cách chuyển kinh nghiệm sang wave tiếp theo.
- **Theo wave:** có thể tái sử dụng blueprint, template và tài liệu, nhưng cần quản lý khác biệt pháp nhân, dữ liệu, lịch và năng lực hỗ trợ; wave sau có thể phụ thuộc kết quả wave trước.

### Mẫu điều kiện chuyển wave

| Cổng | Điều kiện |
|---|---|
| Wave design ready | Blueprint chuẩn và khác biệt địa phương đã duyệt; gap blocker có quyết định |
| Build ready | Cấu hình, tích hợp, dữ liệu và phân quyền cho wave được kiểm tra |
| Test ready | Môi trường, dữ liệu, key user và kịch bản đầu-cuối sẵn sàng |
| Business ready | UAT đạt, đào tạo hoàn tất, người vận hành/đối tác đã nhận runbook |
| Cutover ready | Mock cutover, đối soát, ticket blocker, kế hoạch hỗ trợ và quyết định go/no-go |
| Stabilized | KPI lỗi, ticket, giao dịch tồn và đối soát nằm trong ngưỡng đã duyệt trước khi mở wave kế tiếp |

Không lấy việc pilot đã go-live làm bằng chứng tự động rằng các địa điểm khác sẵn sàng. Cần kiểm tra lại dữ liệu, tích hợp, lịch kho, người dùng và ngoại lệ của từng wave.

## 12. Quản lý rủi ro và kịch bản khi một nhánh bị trễ

| Rủi ro | Tác động lên đường găng | Hành động sớm |
|---|---|---|
| Blueprint/gap decision chậm | Nhiều nhánh cấu hình, tích hợp và dữ liệu cùng bị chờ | Chốt decision owner, hạn, workshop giải quyết và phạm vi phần được phép chạy song song |
| API/sandbox đối tác trễ | Nhánh tích hợp tiêu hao float, SIT không đủ đầu vào | Escalation hợp đồng, mock service có kiểm soát, chốt schema và lịch cấp môi trường |
| Dữ liệu nguồn kém | Mock migration lặp, UAT sai và cutover kéo dài | Profiling sớm, chia lỗi theo owner, đo tỷ lệ xử lý và khóa mapping |
| Chuyên gia cấu hình bị dùng chung | Công việc găng chờ nguồn lực | Resource leveling, phân quyền quyết định, bố trí backup hoặc chuyên gia thay thế |
| Key user không có thời gian | UAT và đào tạo trễ | Đặt lịch trước, người thay thế, bảo vệ thời gian và escalation sponsor |
| Thay đổi sau đào tạo | Tài liệu sai, phải đào tạo lại, regression | Quản lý phiên bản, đánh giá tác động và phê duyệt thay đổi |
| Lỗi dữ liệu/tích hợp ở rehearsal | Không đủ cơ sở cutover | Phân tích root cause, chạy lại phần cần thiết, điều chỉnh ngày theo gate |

### Kịch bản ứng phó

Khi một hoạt động trên đường găng trễ, PM nên đi theo trình tự:

1. Xác nhận **thực tế trễ bao nhiêu**, nguyên nhân và phần công việc còn lại; tránh dựa vào phần trăm hoàn thành cảm tính.
2. Tính lại ES/EF, float và đường găng; xác định nhánh nào vừa trở thành găng.
3. Kiểm tra có thể dùng đầu ra tạm/mốc song song nào mà không vi phạm chất lượng hoặc kiểm soát.
4. Đánh giá tăng nguồn lực, đổi thứ tự, giảm phạm vi, chia wave hay lùi go-live; ghi chi phí và rủi ro.
5. Trình đúng cấp quyết định; cập nhật baseline, stakeholder và hợp đồng nếu cần.
6. Đặt mốc phục hồi ngắn, theo dõi hàng ngày đến khi lấy lại float hoặc có quyết định mới.

**Không được coi là biện pháp phục hồi hợp lệ** nếu bỏ đối soát dữ liệu, bỏ kiểm thử phân quyền, đào tạo người phê duyệt bằng tài khoản dùng chung hoặc chuyển dữ liệu mà chưa có người ký chấp nhận. Những hành động này chỉ che trễ lịch và tạo rủi ro vận hành.

## 13. Theo dõi tiến độ bằng bằng chứng và dự báo

Một báo cáo đường găng hằng tuần nên có:

- **Baseline vs forecast:** ngày bắt đầu/kết thúc gốc, ngày dự báo hiện tại, chênh lệch và lý do.
- **Critical path hiện tại:** chuỗi hoạt động có float bằng 0 hoặc gần 0; ghi cả đường găng phụ nếu có.
- **Float còn lại:** số ngày dự trữ và mức đã tiêu thụ cho hoạt động gần găng.
- **Milestone evidence:** đầu ra được nộp, người duyệt, tiêu chí pass/fail và ngày chấp nhận.
- **Dependencies:** đầu vào từ K/N/T hoặc hệ thống thứ ba, người giao/nhận, hạn và tuổi quá hạn.
- **Blocker/decision:** vấn đề, quyết định cần có, cấp escalation, hạn và tác động nếu không quyết.
- **Resource loading:** key user, chuyên gia ERP, tích hợp, dữ liệu, test và trainer có bị quá tải hoặc xung đột lịch không.
- **Recovery action:** hành động, người chịu trách nhiệm, số ngày có thể thu hồi và chi phí/rủi ro.

Không đo tiến độ chỉ bằng “đã dùng bao nhiêu ngày” hoặc “đã hoàn thành bao nhiêu %”. Một hoạt động chỉ được ghi hoàn thành khi đầu ra đã qua tiêu chí kiểm tra/duyệt; ví dụ API code xong nhưng chưa có retry, log và đối soát thì chưa phải interface ready.

### Bảng trạng thái ví dụ

| Workstream | Baseline | Forecast | Tình trạng | Hành động |
|---|---|---|---|---|
| Cấu hình ERP | Ngày 13 | Ngày 13 | Đúng lịch | Đóng các quyết định còn lại, chuẩn bị regression. |
| Tích hợp | Ngày 15 | Ngày 17 | Trễ 2 ngày, float gốc 3 ngày | Escalate API, chạy mock service phần độc lập, đánh giá float còn lại. |
| Mapping dữ liệu | Ngày 12 | Ngày 13 | Trễ 1 ngày, float gốc 1 ngày | Sponsor yêu cầu chủ dữ liệu xử lý ngoại lệ ưu tiên. |
| Mock migration | Ngày 18 | Ngày 18 | Đúng mốc sớm nhất; D đã dùng hết float | Bảo vệ thời lượng mock load và đối soát; kiểm tra ngay nếu D phát sinh thêm lỗi. |
| Đào tạo chuẩn bị | Ngày 9 | Ngày 9 | Đúng lịch | Hoàn thiện tài liệu khung, giữ phiên bản chờ release candidate. |

Bảng trên là một ảnh chụp quản trị minh họa. Nếu B và D là tiền nhiệm của E, D trễ một ngày có thể làm E bắt đầu trễ nếu B đã xong; nếu C trễ hai ngày nhưng vẫn còn một ngày float sau cập nhật, nhánh C có thể chỉ còn một ngày dự trữ. Phải chạy lại CPM với dữ liệu thực tế để xác định tác động tổng thể, không cộng cơ học các ngày trễ của từng nhóm.

## 14. Readiness gate: nối đường găng với quyết định go-live

Hoàn thành đường găng theo lịch **không tự động chứng minh hệ thống sẵn sàng**. Readiness gate phải kiểm tra cả đầu ra và điều kiện vận hành.

| Nhóm kiểm tra | Điều kiện tối thiểu cần bằng chứng |
|---|---|
| Cấu hình | Quy trình và gap trong phạm vi go-live đã duyệt; cấu hình release candidate có phiên bản; role/SoD được test |
| Tích hợp | Interface trọng yếu đã SIT; retry, duplicate, error queue, monitoring và đối soát có runbook |
| Dữ liệu | Master data và số dư/giao dịch mở đã chuyển thử, đối soát; ngoại lệ có owner và phê duyệt |
| UAT | Chủ quy trình ký; lỗi blocker được đóng hoặc xử lý theo quyền chấp nhận rủi ro |
| Đào tạo | Người dùng/key user trọng yếu được đào tạo; quyền, tài liệu và hỗ trợ tại chỗ sẵn sàng |
| Cutover | Rehearsal đạt, cửa sổ dừng, runbook, rollback/contingency và đầu mối quyết định rõ |
| Vận hành | SLA, lịch trực, ticket intake, monitoring, backup/restore và hỗ trợ hypercare đã bàn giao |
| Kinh doanh | Sponsor/chủ quy trình xác nhận khả năng tiếp tục giao dịch thiết yếu và phương án xử lý ngoại lệ |

Mỗi điều kiện phải có trạng thái **Pass / Fail / Accepted exception**, người kiểm tra, người phê duyệt và bằng chứng. Accepted exception phải ghi rủi ro, giới hạn, người chấp nhận có thẩm quyền và hạn xử lý. Không dùng một điểm tổng trung bình để bù cho một điều kiện bắt buộc chưa đạt.

## 15. Tình huống thực hành: dự báo trễ đường găng

**Tình huống giả định:** Dự án ERP cho một công ty phân phối có mạng CPM tại mục 5, ngày go-live mục tiêu theo kế hoạch là ngày làm việc thứ 40. Tại lần cập nhật kế hoạch sau khi B hoàn tất:

- A (blueprint) đã hoàn thành đúng ngày 5.
- B (cấu hình) đã hoàn thành ngày 13 theo kế hoạch.
- C (tích hợp) dự kiến hoàn thành ngày 17 thay vì ngày 15 vì sandbox của hệ thống CRM được cấp trễ.
- D (mapping dữ liệu) dự kiến hoàn thành ngày 13 thay vì ngày 12 vì chủ dữ liệu cần xác minh mã nhà cung cấp.
- E (build migration/mock load) vẫn cần 5 ngày và phải chờ cả B và D.
- F (SIT) vẫn cần 5 ngày và phải chờ B, C, E.
- Các hoạt động G, H, I, J, K, L giữ nguyên thời lượng và quan hệ trong mạng ví dụ.

**Yêu cầu:**

1. Tính thời điểm sớm nhất mới của E và F.
2. Tính lại ngày go-live dự báo nếu không có biện pháp rút ngắn.
3. Xác định nhánh nào đang trở thành đường găng; còn bao nhiêu float ở C?
4. Đề xuất hai biện pháp phục hồi hợp lý và một biện pháp không được dùng để ép giữ ngày go-live.
5. Nêu bằng chứng cần có trước khi PM đề xuất lại ngày cutover.

<details>
<summary>Đáp án và cách tính</summary>

1. B kết thúc ngày 13; D kết thúc ngày 13. E chờ cả hai nên bắt đầu ngày 13, kết thúc ngày **18**. C kết thúc ngày 17; F chờ B (13), C (17) và E (18), nên F bắt đầu ngày **18**, kết thúc ngày **23**.
2. F vẫn kết thúc ngày 23 như ví dụ gốc; H bắt đầu 23, kết thúc 26; I kết thúc 31; J kết thúc 35; K kết thúc 38; L kết thúc **40**. Với dữ kiện này, trễ riêng C và D **được hấp thụ bởi quan hệ hội tụ và float ban đầu**; ngày go-live chưa đổi. Đây là lý do phải tính mạng thay vì cộng hai ngày trễ một cách máy móc.
3. Sau cập nhật, C kết thúc 17 trong khi F cần bắt đầu 18, nên C còn **1 ngày float**. Nhánh D kết thúc 13, E bắt đầu 13 nên D đã dùng hết float ban đầu và trở thành nhánh găng tới E: A → D → E → F → H → I → J → K → L (40 ngày). Nhánh A → B → E cũng cùng tới E ở ngày 13; có thể có nhiều nhánh găng hội tụ.
4. Biện pháp hợp lý: (a) dùng mock service có kiểm soát để hoàn tất test kỹ thuật độc lập của connector trong khi sandbox chờ, sau đó retest trên CRM thật; (b) bố trí chủ dữ liệu và người thay thế xử lý mapping theo phiên ưu tiên, chỉ khi quy tắc được phê duyệt. Không bỏ kiểm tra mapping hoặc đối soát, không dùng dữ liệu giả để ký UAT như dữ liệu thật.
5. Cần có API/endpoint thật và bằng chứng SIT; mapping được chủ dữ liệu ký; mock migration và đối soát; test đầu-cuối; lịch key user/UAT; cutover rehearsal, thời gian thực tế từng bước; danh sách blocker/ngoại lệ và chữ ký readiness. Nếu có thay đổi nguồn lực hoặc logic, cập nhật CPM và baseline/forecast trước khi trình quyết định.

</details>

## 16. Checklist lập và quản lý đường găng ERP

Trước khi duyệt lịch tích hợp, dữ liệu, cấu hình và đào tạo, PM có thể rà:

1. **WBS đủ chi tiết:** mỗi hoạt động có mã, owner, thời lượng, đầu ra và tiêu chí hoàn thành.
2. **Phụ thuộc đúng logic:** ghi rõ FS/SS/FF, đầu vào, lag/lead, nguồn cung cấp và điều kiện nghiệm thu.
3. **Mạng có các điểm hội tụ:** cấu hình, tích hợp, dữ liệu và đào tạo được nối tới SIT/UAT/cutover.
4. **CPM được tính và cập nhật:** có ES/EF/LS/LF, total float, nhiều đường găng nếu có và lịch làm việc thật.
5. **Nguồn lực có thể huy động:** key user, chủ dữ liệu, kiến trúc, chuyên gia ERP, tester và trainer không bị phân bổ trùng.
6. **Đầu vào ngoài dự án có mốc:** API, sandbox, dữ liệu, quyền, phê duyệt, hợp đồng nhà cung cấp thứ ba.
7. **Đào tạo đúng phiên bản:** tài liệu khung chuẩn bị sớm, lớp cuối trên release candidate, có đánh giá năng lực.
8. **Rủi ro có hành động trước khi hết float:** cảnh báo, escalation, recovery option và người quyết định.
9. **Thay đổi có kiểm soát:** mọi CR đánh giá ảnh hưởng tới đường găng, test, dữ liệu, đào tạo và chi phí.
10. **Readiness gate có bằng chứng:** không chỉ dựa vào % hoàn thành hoặc ngày mục tiêu; có người ký từng điều kiện bắt buộc.

Một kế hoạch ERP đáng tin cậy cho thấy rõ **công việc nào đang quyết định ngày hoàn thành, công việc nào có thể trễ trong giới hạn, phụ thuộc nào phải được giải quyết và bằng chứng nào cho phép chuyển bước**. Khi đường găng được quản lý cùng chất lượng dữ liệu, tích hợp, cấu hình và năng lực người dùng, PM có thể dự báo sớm, điều phối nguồn lực và đưa ra quyết định go-live có căn cứ.
