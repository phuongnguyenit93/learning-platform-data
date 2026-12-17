# Chọn graphical view, SQL view hoặc transformation flow

> **Trọng tâm bài học:** Chọn graphical hay SQL là chọn cách diễn đạt logic; chọn virtual, persistence hay target của flow là chọn cách phục vụ và duy trì kết quả. Cùng sáu dòng đầu ra vẫn có thể khác khóa, dấu tiền hoặc mốc dữ liệu nên tên công cụ không thay thế bằng chứng đối chiếu.
> **Nguyên tắc cốt lõi:** Chốt hợp đồng nguồn, grain, quyền và độ mới trước; chỉ chọn phương án vượt qua các cổng bắt buộc, rồi kiểm khóa/payload và tổng theo currency tại cùng cut.

## Mục tiêu học tập

- Phân biệt cách biểu diễn logic với cách lưu và phục vụ kết quả, kể cả view transform bên trong flow.
- Lập phiếu loại phương án theo nguồn, loại space, quyền, độ mới và khả năng vận hành.
- Thiết kế cùng một hợp đồng filter/left join bằng graphical và SQL mà không đổi grain hoặc dấu tiền.
- Tính và đối chiếu tập khóa, payload và tổng VND/USD của S0, S1 và target còn dữ liệu cũ.
- Phát hiện mất dòng 0, fan-out và thiếu xử lý khóa vắng dù count hoặc một tổng có vẻ đúng.
- Viết quyết định có lý do, điều kiện xem lại và giới hạn bằng chứng, không gán kết quả mô phỏng cho SAP runtime.

## 1. Chọn cách phục vụ dữ liệu trước khi chọn trình soạn thảo

Trong chương **Biến đổi Datasphere** của module **SAP_DATA_ANALYTICS**, quyết định cần đưa ra không chỉ là kéo thả hay viết SQL. Cần biết báo cáo phải đọc trạng thái nào của chứng từ, phép biến đổi được tính lúc nào, kết quả được lưu ở đâu, và ai chịu trách nhiệm chứng minh số liệu đúng.

Module hướng tới sản phẩm dữ liệu và báo cáo có thể đối chiếu với chứng từ SAP, từ CDS, SAP Datasphere và BW/4HANA đến SAP Business Data Cloud và SAP Analytics Cloud. Trong bài này, dữ liệu nguồn được giả định đã vào các local table phù hợp. Không hướng dẫn lại kết nối, trích xuất CDS, replication flow hay xây story. Đầu ra là **một quyết định thiết kế có bằng chứng**, không phải một tenant được cấu hình.

**Ranh giới thực hành:** Mọi tên object, chứng từ, thời điểm và số tiền bên dưới là tổng hợp. Mã JavaScript chỉ tính trên mảng trong bộ nhớ; không đọc dữ liệu doanh nghiệp, gọi SAP, tạo connection, ghi bảng, deploy hay lập lịch. SQL là bản thiết kế read-only cho các object giả định, chưa được validate hoặc chạy bằng SAP HANA. Không nhập token, mật khẩu hoặc dữ liệu cá nhân để làm bài.

Hai câu hỏi độc lập cần được giữ riêng:

1. **Diễn đạt logic bằng cách nào?** Graphical view hay SQL view; bên trong một transformation flow cũng có thể dùng graphical view transform hoặc SQL view transform.
2. **Cấp kết quả cho người đọc bằng cách nào?** Truy vấn virtual, đọc persistence của view, hay đọc local table được một transformation flow nạp theo từng lần chạy.

Vì vậy, “SQL hay flow?” không phải phép so sánh hoàn chỉnh. SQL có thể là cách biểu diễn logic trong flow. Tương tự, “graphical view không lưu dữ liệu, flow có lưu dữ liệu” là một cách nhớ thiếu: bản thân view có thể được cấu hình persistence khi đáp ứng điều kiện sản phẩm.

### 1.1 Bốn phương án cần phân biệt

| Phương án | Đơn vị thiết kế | Kết quả mà consumer đọc | Câu hỏi vận hành không được bỏ qua |
|---|---|---|---|
| Graphical view, virtual access | Các node nguồn, join, filter, calculation, projection, aggregation | Kết quả logic trên dữ liệu mà nguồn của view hiện cung cấp | Nguồn local/remote đang mới tới mốc nào? Truy vấn có đáp ứng tải được đo không? |
| SQL view, virtual access | Câu truy vấn hoặc SQLScript table function theo khả năng được hỗ trợ | Cũng là kết quả logic; viết mã không tự biến nó thành bảng snapshot | Logic có test, người bảo trì, hợp đồng output và giới hạn tài nguyên không? |
| View có persistence | Vẫn là view, cộng một cơ chế refresh persistence | Dữ liệu từ persistence theo trạng thái và phạm vi đã được cập nhật | Lần refresh nào đã thành công? Có đang đọc dữ liệu cũ hoặc chỉ một phần tham số không? |
| Transformation flow → local table | View transform, mapping, target và thiết lập lần nạp | Dữ liệu đã được ghi vào target ở các lần chạy có hiệu lực | Run nào tạo dữ liệu? Khóa, load type, xử lý lần chạy lại và phần không còn ở nguồn là gì? |

Đây là ma trận ra quyết định cho tình huống, không phải lời hứa về tốc độ. Không suy ra SQL nhanh hơn graphical, hoặc flow luôn nhanh hơn view, từ tên loại object.

## 2. Ranh giới sản phẩm cần xác minh

### 2.1 Graphical view: ưu tiên khả năng nhìn và rà soát luồng logic

Graphical view cho phép kết hợp nguồn và các phép biến đổi bằng sơ đồ; có thể xem SQL được sinh cho node. Đây là điểm bắt đầu phù hợp khi logic chủ yếu là projection, filter, join và các phép tính mà nhóm có thể giải thích trực tiếp trên luồng. Người rà soát vẫn phải kiểm điều kiện join, grain và tập dòng qua mỗi node. [SAP: Creating a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-graphical-view-27efb47.md).

**Khuyến nghị cho bài:** Nếu người vận hành nghiệp vụ cần chỉ ra dòng chứng từ biến mất ở node nào, một sơ đồ ngắn dễ quan sát có giá trị hơn một sơ đồ dài che logic trong nhiều tầng. Tách lớp chỉ khi mỗi lớp có một hợp đồng rõ; không tạo hàng chục view chỉ để thay một điều kiện đơn giản.

Graphical không có nghĩa là không cần SQL: filter và calculated column vẫn chứa biểu thức. Mô hình không có lỗi cú pháp vẫn có thể nhân đôi tiền vì join sai. Nhãn cardinality cũng không thay thế phép kiểm tính duy nhất của bảng tham chiếu.

### 2.2 SQL view: chọn khi văn bản giúp diễn đạt và kiểm soát logic tốt hơn

SQL view hỗ trợ SQL Standard Query và SQLScript Table Function. Trình soạn thảo dùng technical name; cần kiểm tra cấu trúc output và cú pháp được Datasphere hỗ trợ, không coi đây là quyền chạy mọi câu lệnh của một cơ sở dữ liệu bất kỳ. [SAP: Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md).

**Khuyến nghị cho bài:** Chọn SQL khi logic cần được rà soát dưới dạng văn bản, nhóm có người bảo trì, hoặc một biểu thức được hỗ trợ sẽ rõ hơn nhiều node lồng nhau. Quyết định phải kèm test về null, khóa, dấu tiền, đơn vị và thời điểm. Không dùng SQLScript chỉ vì nghe “mạnh hơn”; chọn cách đơn giản nhất biểu đạt đầy đủ quy tắc.

Cùng một phép join và filter có thể được thể hiện bằng cả graphical và SQL. Khi đó, tiêu chí phân biệt thường là khả năng giải thích, review và bảo trì. Hiệu năng cần bằng chứng đo trên dữ liệu, quyền và cấu hình tương ứng; độ dài mã hay số node không phải số đo runtime.

### 2.3 Persistence của view: tối ưu đường đọc, không tự thành hồ sơ chốt sổ

SAP cho phép persist view đã deploy; khi truy cập có thể đọc từ persistence thay vì tính lại trên các nguồn. Refresh thành công thay dữ liệu persistence; trong lúc refresh hoặc khi lỗi, dữ liệu cũ có thể vẫn phục vụ. Do đó phải đọc cả trạng thái, phạm vi và mốc cập nhật, không chỉ thấy tên view tồn tại. [SAP: Persisting and Monitoring Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisting-and-monitoring-views-9af04c9.md).

**Suy luận thiết kế:** Persistence giúp tách một phần chi phí tính toán khỏi các lần truy vấn, nhưng không tự chứng minh nguồn đã đủ hoặc tạo lịch sử bất biến. Nếu cần tái lập báo cáo cuối ngày, còn phải lưu phạm vi, phiên bản quy tắc, mốc nguồn và bằng chứng đã đối chiếu. Không lấy “Last Updated lúc 09:00” làm đồng nghĩa “chứng từ nguồn đầy đủ tới 09:00”.

### 2.4 Transformation flow: một lần chạy đưa kết quả vào target

Transformation flow đọc nguồn được hỗ trợ, áp dụng biến đổi và ghi vào local target; một run kết thúc thay vì là một truy vấn virtual đang mở. Flow có thể dùng graphical view transform hoặc SQL view transform; nguồn và điều kiện delta có giới hạn riêng. Không được giả định mọi remote table hoặc mọi view có data access control đều là nguồn hợp lệ. [SAP: Creating a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md).

Nếu nguồn bị hạn chế vì data access control hoặc loại object, **không bỏ cơ chế bảo vệ để làm flow chạy**. Ghi “chưa đủ điều kiện” và nhờ chủ dữ liệu thiết kế một nguồn trung gian được phê duyệt, vẫn bảo toàn giới hạn chia sẻ. Người viết bài không cấp quyền và không tạo nguồn đó.

Thiết lập target quyết định hành vi nạp. Tài liệu SAP phân biệt Delete All Before Loading với insert/upsert; cập nhật bản ghi hiện có cần primary key của target. Vì vậy, “Initial Only” không được tự dịch thành “mỗi lần chạy thay đúng toàn bộ snapshot”. [SAP: Create or Add a Target Table to a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md).

**Suy luận thiết kế:** Khi một khóa vắng trong tập kết quả mới, không thể mặc định một phép upsert sẽ xóa khóa cũ. Muốn target đại diện một snapshot, cần hợp đồng thay thế hoặc xử lý xóa được hỗ trợ và được phép, rồi readback. Không lấy ví dụ mảng bên dưới làm chỉ dẫn xóa bảng sản xuất.

### 2.5 View transform không phải view tái sử dụng độc lập

SQL view transform và graphical view transform là thành phần của transformation flow. Không save/deploy riêng secondary editor như một view độc lập; phải xem vòng đời của flow cha. Chọn SQL trong flow cũng phải theo tập hàm và giới hạn nguồn được tài liệu nêu. [SAP: Create an SQL View in a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md), [SAP: Create a Graphical View in a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/create-a-graphical-view-in-a-transformation-flow-c65e37c.md).

Bài tập chính chỉ xét **standard space với SAP HANA Database**, local source và phép biến đổi toàn tập, không bật delta capture. Không suy mô hình SQL/HANA này sang transformation flow trên file space/Spark. Graphical/SQL view độc lập và view transform bên trong flow là các tính năng khác nhau; phải đối chiếu đúng loại space, runtime và release trước khi chọn.

## 3. Phiếu quyết định: câu hỏi nào loại được phương án nào?

### 3.1 Hợp đồng tối thiểu trước khi chọn

| Nội dung phải chốt | Ví dụ câu trả lời có thể kiểm tra | Câu trả lời chưa đủ |
|---|---|---|
| Consumer | Nhóm đối chiếu tháng 12 đọc bảng tổng theo company/currency/cost group, có drill-down về khóa chứng từ | “Cho dashboard” |
| Grain | Một dòng nguồn là một journal item theo bảy thành phần khóa | “Một dòng là một chứng từ” |
| Quy tắc | Giữ dấu nguồn, không đổi tỷ giá; left join danh mục duy nhất theo company/center | “Làm sạch dữ liệu” |
| Mốc dữ liệu | S0 hoặc S1 có mã snapshot tổng hợp; khi nghiệm thu thật cần mốc nguồn tái lập được | “Dữ liệu mới nhất” |
| Độ mới | Nêu riêng thời điểm nguồn, dữ liệu tới local, refresh/run, consumer readback | “Live connection nên live hết” |
| Lưu trữ | Chỉ cần kết quả hiện hành, hoặc cần một target và hồ sơ từng batch | “Persist cho chắc” |
| Quyền | Nguồn, target, chia sẻ và consumer nằm trong phạm vi được duyệt | “Có quyền admin thì được” |
| Tải | Khối lượng và tải đồng thời phải đo, có giới hạn và người theo dõi | “SQL sẽ nhanh” |
| Thất bại | Không công bố batch mới khi chưa đối chiếu; báo rõ người đọc còn thấy batch cũ hay không | “Run lỗi thì chạy lại” |
| Bảo trì | Có chủ logic, test tương đương, người quản lịch và quy trình đổi schema | “Sau này tính” |

### 3.2 Thứ tự ra quyết định

1. **Loại phương án không hỗ trợ nguồn/space/quyền.** Chưa đủ bằng chứng thì ghi UNVERIFIED, không cộng điểm cảm tính để lấn qua điều kiện bắt buộc.
2. **Chọn hợp đồng đọc.** Cần kết quả theo dữ liệu hiện có của nguồn hay một kết quả được tạo ở mốc đã kiểm? Có chấp nhận refresh trễ không?
3. **Chọn cách biểu diễn logic.** Nếu graphical và SQL cùng đáp ứng, ưu tiên khả năng review và bảo trì của nhóm.
4. **Đánh giá persistence hoặc target khi có lý do.** Lý do có thể là tải lặp, ranh giới batch, hoặc cần một bảng giao nhận, không phải “bảng luôn tốt hơn view”.
5. **Chốt kiểm soát theo lựa chọn.** View cần kiểm semantic/freshness; persistence cần thêm refresh/readback; flow cần thêm mapping, target key, run, nạp lại và dữ liệu cũ.
6. **Giữ phương án lùi và điều kiện xem lại.** Khi tải hoặc yêu cầu thay đổi, kiểm lại thay vì coi lựa chọn ban đầu là vĩnh viễn.

| Nhu cầu trong tình huống | Lựa chọn khởi đầu đề xuất | Điều kiện làm thay đổi lựa chọn |
|---|---|---|
| Rà soát các phép lọc/join đơn giản, nguồn local đã đủ mốc | Graphical view virtual | Sơ đồ khó đọc hoặc có biểu thức phù hợp SQL rõ hơn; phải chứng minh tương đương |
| Quy tắc thuận tiện review bằng mã, không yêu cầu một target batch | SQL view virtual | Nhóm không có khả năng bảo trì hoặc output khó kiểm; cân nhắc graphical/lớp nhỏ hơn |
| Cùng kết quả được đọc lặp, chấp nhận độ trễ refresh | View với persistence sau khi đo và kiểm điều kiện | Độ mới không đạt, memory/storage không đủ, hoặc yêu cầu hồ sơ batch riêng |
| Giao một kết quả local table có run/batch và kiểm soát nạp | Transformation flow, chọn graphical/SQL transform theo logic | Nguồn không hợp lệ, không kiểm soát được target/retry, hoặc chưa thực sự cần lưu kết quả |
| Muốn lịch sử bất biến có thể tái lập sau nhiều lần cập nhật | Chưa phương án nào tự đủ | Thiết kế thêm batch identity, lưu giữ, quyền, nguồn cùng mốc và bằng chứng; không tự coi persistence/flow là audit archive |

Không cộng một bảng điểm tổng để cho phép một phương án vi phạm nguồn, quyền hoặc độ mới bắt buộc thắng phương án hợp lệ. Điểm về thuận tiện chỉ dùng **sau** các cổng bắt buộc.

### 3.3 Luồng lựa chọn và cổng kiểm chứng

```mermaid
flowchart TD
    A["Chốt consumer, grain, cut và quyền"] --> B{"Nguồn và space được hỗ trợ?"}
    B -- Chưa đủ --> U["UNVERIFIED: bổ sung bằng chứng"]
    B -- Có --> C["Chọn hợp đồng đọc và độ mới"]
    C --> D{"Cần một target do run tạo?"}
    D -- Có --> E["Đánh giá transformation flow và hợp đồng nạp"]
    D -- Không --> F["Chọn graphical hoặc SQL theo logic và bảo trì"]
    F --> G{"Có nhu cầu persistence đã kiểm?"}
    G -- Không --> V["Giữ virtual access"]
    G -- Có --> P["Kiểm refresh và dữ liệu đang phục vụ"]
    E --> R["Đối chiếu khóa, payload, currency và cut"]
    V --> R
    P --> R
    R --> Q{"Đủ bằng chứng theo hợp đồng?"}
    Q -- Không --> H["HOLD: chưa công bố kết quả"]
    Q -- Có --> K["Ghi quyết định và điều kiện xem lại"]
```

Sơ đồ là quy trình ra quyết định của bài, không phải một task chain SAP tự chạy. Nhánh flow vẫn phải chọn graphical hoặc SQL cho phần biến đổi; nhánh persistence không biến view thành kho lịch sử bất biến.

## 4. Tình huống xuyên suốt: cùng sáu dòng, khác số liệu

### 4.1 Đề bài và phạm vi

Nhóm tài chính cần sản phẩm đối chiếu chứng từ tháng 12/2026 của công ty `VN10`. Dữ liệu đã nằm trong local table tổng hợp `SYN_JOURNAL_LOCAL`; danh mục `SYN_CENTER_LOCAL` đã được phê duyệt cho cùng phạm vi. Không dùng dữ liệu SAP thật.

Hợp đồng nguồn:

- Khóa đủ: `system + client + ledger + company + fiscalYear + document + item`.
- Phạm vi: `LAB_S4`, client `100`, ledger `0L`, company `VN10`, năm tài chính `2026`, posting date từ `2026-12-01` đến trước `2027-01-01`.
- `signedMinor` đã có dấu nghiệp vụ; không đảo dấu lần nữa theo loại tài khoản.
- Với fixture: VND dùng đơn vị nguyên đồng; USD dùng cent. Chưa có chuyển đổi tiền tệ, không cộng hai currency thành một tổng.
- `document`, `item`, client là chuỗi để giữ số 0 đầu. `id` chỉ là nhãn để đọc bài, không thay khóa.
- Danh mục phải duy nhất theo `company + center`; không có match thì `costGroup=UNASSIGNED`. Dòng 0 và dòng thiếu center vẫn phải có mặt.
- So hai triển khai phải cùng snapshot, cùng quy tắc và cùng phạm vi quyền. Không so view đọc S1 với target đang chứng nhận S0 rồi kết luận logic khác nhau.

### 4.2 Bộ nguồn S0

Mọi dòng có `system=LAB_S4`, `client=100`, `ledger=0L`, `fiscalYear=2026`, `item=001`. Các giá trị khác như sau:

| Nhãn | Company | Document | Posting date | Currency | signedMinor | Center |
|---|---|---|---|---|---:|---|
| J01 | VN10 | 000001 | 2026-12-01 | VND | 1200000 | A |
| J02 | VN10 | 000002 | 2026-12-02 | VND | -200000 | B |
| J03 | VN10 | 000003 | 2026-12-03 | USD | 12500 | A |
| J04 | VN10 | 000004 | 2026-12-04 | USD | -500 | A |
| J05 | VN10 | 000005 | 2026-12-05 | VND | 0 | null |
| J06 | VN10 | 000006 | 2026-12-06 | VND | 300000 | B |
| J07 | VN20 | 000007 | 2026-12-07 | VND | 700000 | A |
| J08 | VN10 | 000008 | 2026-11-30 | VND | 900000 | A |

Danh mục ba dòng:

| Company | Center | Cost group |
|---|---|---|
| VN10 | A | OPERATIONS |
| VN10 | B | SALES |
| VN20 | A | OTHER_COMPANY |

Ở S0, tám dòng nguồn cho sáu dòng trong phạm vi. Phép enrich đúng giữ sáu khóa. Ba dòng A có tổng VND `1200000` và USD `12000`; hai dòng B có VND `100000`; dòng thiếu center có VND `0`. Tổng toàn phạm vi là **VND 1300000**, **USD 12000 cent = 120,00 USD**.

Dòng J05 không làm thay đổi tổng tiền nhưng chứng minh phép join không tự loại một khóa. Nếu mục đích thực sự yêu cầu loại dòng đó, phải đổi hợp đồng và báo số bị loại, không lén đổi join.

### 4.3 Bộ nguồn S1 là ca độc lập sau thay đổi

S1 bắt đầu từ S0 rồi có đúng bốn thay đổi:

1. J02 được sửa `signedMinor=-250000`.
2. J03 được sửa `signedMinor=13000`.
3. J06 không còn trong trạng thái nguồn S1.
4. Thêm J09: VN10, document `000009`, item `001`, posting date `2026-12-09`, VND `75000`, center A; các thành phần khóa chung giữ nguyên.

J07/J08 vẫn ngoài phạm vi. Đây là hai trạng thái tổng hợp cho việc học, **không mô phỏng cơ chế CDC hoặc thứ tự commit của SAP**. Bài không giải thích vì sao J06 vắng; khi làm thật phải có ngữ nghĩa và bằng chứng nguồn trước khi diễn giải thành xóa nghiệp vụ.

| Kiểm soát | S0 | S1 |
|---|---:|---:|
| Số dòng nguồn trước lọc | 8 | 8 |
| Số dòng trong phạm vi | 6 | 6 |
| Khóa phân biệt sau enrich đúng | 6 | 6 |
| VND/OPERATIONS | 1200000 | 1275000 |
| VND/SALES | 100000 | -250000 |
| VND/UNASSIGNED | 0 | 0 |
| Tổng VND | 1300000 | 1025000 |
| Tổng USD minor | 12000 | 12500 |

Số dòng bằng nhau không có nghĩa là cùng tập chứng từ: S1 thêm J09, thiếu J06 và đổi payload của J02/J03 so với S0. Đó là lý do chọn object không được kết thúc bằng một ảnh chụp count.

## 5. Diễn đạt cùng quy tắc bằng graphical và SQL

### 5.1 Thiết kế graphical trên giấy

Chuỗi logic đề xuất:

1. Chọn nguồn local đã đúng hợp đồng và mốc, không suy từ thời điểm preview rằng nó đồng bộ tức thời với S/4HANA.
2. Filter theo toàn bộ scope ở mục 4.1; kiểm đầu ra S0/S1 đều sáu dòng.
3. Kiểm danh mục duy nhất theo company/center bằng một phép kiểm riêng; nếu trùng thì HOLD trước khi dùng kết quả enrich.
4. Left join nguồn với danh mục trên **cả company và center**.
5. Calculated column gán `UNASSIGNED` khi không có cost group.
6. Projection giữ đủ khóa chứng từ, posting date, currency, signedMinor, center và cost group.
7. Từ lớp chi tiết đó, tạo lớp tổng hợp riêng theo company/currency/cost group, có count để giữ bằng chứng dòng 0.

Graphical view không tự chạy bước kiểm số 3 như một cổng nghiệp vụ chỉ vì người thiết kế mô tả nó ở đây. Phép kiểm đó phải trở thành một kiểm soát được triển khai và có người chịu trách nhiệm trong môi trường thật.

Grain của lớp tổng hợp không còn là journal item. Không đặt khóa journal item lên output tổng và không so sáu dòng chi tiết với bốn nhóm tổng. Muốn đối chiếu số tiền, phải đưa cả hai về cùng grain và cùng cut; muốn kiểm thiếu dòng, dùng lớp chi tiết.

### 5.2 SQL view tương ứng: truy vấn chỉ đọc, chưa chạy SAP

Giả định local table có tên cột in hoa dưới đây và các kiểu dữ liệu theo hợp đồng. Không có SQL tạo bảng, đổi quyền hoặc phát lệnh nạp. Cần xác minh tên/kiểu thực trước khi dùng ở một sandbox được cấp quyền.

```sql
SELECT
    j."SYSTEM_ID", j."CLIENT_ID", j."LEDGER", j."COMPANY",
    j."FISCAL_YEAR", j."DOCUMENT", j."ITEM",
    j."POSTING_DATE", j."CURRENCY", j."SIGNED_MINOR", j."CENTER",
    COALESCE(c."COST_GROUP", 'UNASSIGNED') AS "COST_GROUP"
FROM "SYN_JOURNAL_LOCAL" AS j
LEFT JOIN "SYN_CENTER_LOCAL" AS c
    ON j."COMPANY" = c."COMPANY"
   AND j."CENTER" = c."CENTER"
WHERE j."SYSTEM_ID" = 'LAB_S4'
  AND j."CLIENT_ID" = '100'
  AND j."LEDGER" = '0L'
  AND j."COMPANY" = 'VN10'
  AND j."FISCAL_YEAR" = '2026'
  AND j."POSTING_DATE" >= DATE'2026-12-01'
  AND j."POSTING_DATE" < DATE'2027-01-01'
```

COALESCE trong SELECT không chữa join fan-out. Nếu danh mục có hai dòng cùng company/center, mỗi dòng nguồn phù hợp vẫn có hai đầu ra. Không dùng DISTINCT để xóa dấu vết: có thể che lỗi hoặc làm mất hai journal item hợp lệ có số tiền giống nhau.

Một kiểm tra read-only độc lập cho danh mục có dạng:

```sql
SELECT "COMPANY", "CENTER", COUNT(*) AS "ROWS_PER_KEY"
FROM "SYN_CENTER_LOCAL"
GROUP BY "COMPANY", "CENTER"
HAVING COUNT(*) > 1
```

Kết quả mong đợi của kiểm tra này là rỗng. Đó chỉ là một cổng duy nhất; không có dòng trùng danh mục vẫn chưa chứng minh đúng version danh mục, đủ nguồn hoặc đúng mọi payload.

### 5.3 Khi nào cùng logic nên chuyển vào flow?

Giả sử có yêu cầu mới: giao một local target của batch đã đối chiếu để các consumer không phải tính lại toàn bộ enrich, và có chủ quản run/mapping. Khi ấy có thể đặt logic tương đương trong view transform của transformation flow và map ra target.

Quyết định đó bổ sung trách nhiệm, không xóa trách nhiệm cũ:

- Hợp đồng target phải nói rõ chi tiết hay tổng hợp, khóa nào và phạm vi nào.
- Input/output mapping phải giữ dấu, currency, độ dài khóa và kiểu số; auto-map theo tên không đủ là chứng cứ.
- Cần phân biệt một bảng hiện hành với một bảng lịch sử có batch ID. Chạy flow nhiều lần vào cùng khóa không tự giữ các phiên bản cũ.
- Cần xác minh load type và settings đúng target hiện hữu. Không tự bật tùy chọn xóa toàn bộ chỉ vì muốn bài tập đơn giản.
- Khi chuyển từ S0 sang S1, phải kiểm J06 còn ở target hay đã được xử lý theo hợp đồng. Chỉ cập nhật/insert sáu dòng S1 chưa đủ chứng minh target có đúng sáu dòng.
- Lịch chạy phải tính dependency với lần nạp nguồn. “Đúng giờ 09:00” không đảm bảo nguồn tháng 12 đã đủ vào lúc đó.

## 6. Cùng logic, khác thời điểm phục vụ

### 6.1 Lịch tổng hợp để nhận diện các mốc

| Mốc tổng hợp | Dữ kiện của ca | Có thể kết luận | Không thể kết luận |
|---|---|---|---|
| 01:00Z | Local source chứng nhận S0; persistence và target fixture được chụp từ S0 | Ba nơi đang có cùng cut S0 nếu đã đối chiếu | S0 chứa mọi chứng từ SAP thật tới 01:00Z |
| 01:05Z | Local source đổi sang S1; persistence/target chưa cập nhật | Truy vấn virtual lên local source S1 có thể trả S1 theo giả định fixture | Persistence và target tự đổi theo nguồn |
| 01:06Z | Consumer đọc virtual S1 và persistence S0 | Chênh lệch có thể do cut khác nhau | SQL sai còn graphical đúng, hoặc ngược lại |
| 01:10Z | Refresh persistence được dự kiến, nhưng chưa có readback | Đang có kế hoạch/lịch, không phải kết quả | Dữ liệu mới đã được consumer thấy |
| 01:12Z | Fixture chứng minh kết quả mới khớp S1 | PASS phép tính fixture ở cut S1 | SAP tenant đã chạy, quyền và runtime đã được kiểm |

Mốc UTC được ghi với `Z`. Ví dụ `01:05Z` là `08:05+07:00`, không phải hai thời điểm khác nhau. Khi lấy log thật, cần biết múi giờ và ý nghĩa từng trường; không tự coi thời điểm flow kết thúc là thời điểm phát sinh chứng từ.

### 6.2 Tính độ trễ theo bằng chứng, không theo tên connection

Nếu local source mới tới một mốc cũ, view virtual cũng không tạo được chứng từ mà nguồn chưa có. Nếu view persistence đang ở S0, một kết nối live từ công cụ báo cáo chỉ đọc live **lớp đang được phục vụ**, không tự bỏ qua persistence để lấy S1.

Trong tình huống, cho rằng đã chứng nhận local S1 lúc 01:05Z và consumer đang đọc S0 lúc 01:06Z. Ta biết consumer chưa phản ánh S1. Chưa đủ dữ kiện để tính độ trễ so với **SAP nguồn gốc** vì chưa có mốc hoàn chỉnh của hệ thống nguồn và bằng chứng bàn giao. Ghi UNKNOWN cho phần đó thay vì ước lượng bằng đồng hồ màn hình.

Nếu cần cutoff “đủ chứng từ tới 08:00+07:00”, cần định nghĩa “đủ” ở phạm vi source, xác nhận mốc đó đã tới local, rồi kiểm kết quả view/persistence/target. MAX của một timestamp không chứng minh không có lỗ hổng giữa các bản ghi.

### 6.3 Snapshot vận hành khác snapshot kiểm toán

Một mảng chụp S0 trong bài giúp minh họa thời điểm; không có quyền suy từ đó rằng persisted view là kho lịch sử hoặc target flow là bất biến. Một hồ sơ tái lập báo cáo cần ít nhất:

- Định danh snapshot/batch và mốc nguồn có thể đối chiếu.
- Phiên bản logic/filter/danh mục, không chỉ technical name.
- Grain, phạm vi quyền, đơn vị và cách hiểu dấu.
- Kết quả kiểm khóa/payload và tổng kiểm soát theo currency.
- Bằng chứng consumer đọc đúng phiên bản/cut, không chỉ log nạp thành công.
- Quy tắc lưu giữ và người được xem, tránh chia sẻ dữ liệu vượt phạm vi.

Không lưu nội dung nhạy cảm nhiều hơn mức cần thiết để chứng minh kết quả. Khi cần bằng chứng vận hành thật, chỉ dùng vị trí và người nhận đã được cho phép.

## 7. Oracle trong bộ nhớ: kiểm cả lựa chọn sai thường gặp

Mã sau là bộ kiểm tổng hợp tự chứa. Chạy bằng JavaScript runtime hỗ trợ ES2022. Không có thư viện bên ngoài, filesystem, network, SQL engine hay truy cập SAP. `transform` chỉ tạo mảng mới; `cached0`, `flowTarget0` là bản sao mảng, **không mô phỏng triển khai persistence hoặc transaction của SAP**.

Oracle độc lập được nhập ở `expected0` và `expected1` theo bảng dữ kiện; không lấy tổng đích làm chuẩn cho chính đích. Bộ kiểm so đúng các cột output đã nêu, và kiểm đầy đủ bảy thành phần khóa qua scope cố định của fixture. Không dùng nhãn `id` như khóa nghiệp vụ.

```javascript
"use strict";
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const clone = x => structuredClone(x);
const base = { system: "LAB_S4", client: "100", ledger: "0L",
               company: "VN10", fiscalYear: "2026", item: "001" };
const source0 = [
  { ...base, id:"J01", document:"000001", date:"2026-12-01", currency:"VND", signedMinor:1200000, center:"A" },
  { ...base, id:"J02", document:"000002", date:"2026-12-02", currency:"VND", signedMinor:-200000, center:"B" },
  { ...base, id:"J03", document:"000003", date:"2026-12-03", currency:"USD", signedMinor:12500, center:"A" },
  { ...base, id:"J04", document:"000004", date:"2026-12-04", currency:"USD", signedMinor:-500, center:"A" },
  { ...base, id:"J05", document:"000005", date:"2026-12-05", currency:"VND", signedMinor:0, center:null },
  { ...base, id:"J06", document:"000006", date:"2026-12-06", currency:"VND", signedMinor:300000, center:"B" },
  { ...base, company:"VN20", id:"J07", document:"000007", date:"2026-12-07", currency:"VND", signedMinor:700000, center:"A" },
  { ...base, id:"J08", document:"000008", date:"2026-11-30", currency:"VND", signedMinor:900000, center:"A" }
];
const source1 = source0.filter(r => r.id !== "J06").map(r => ({ ...r,
  signedMinor: r.id === "J02" ? -250000 : r.id === "J03" ? 13000 : r.signedMinor
}));
source1.push({ ...base, id:"J09", document:"000009", date:"2026-12-09",
               currency:"VND", signedMinor:75000, center:"A" });
const centers = [
  { company:"VN10", center:"A", group:"OPERATIONS" },
  { company:"VN10", center:"B", group:"SALES" },
  { company:"VN20", center:"A", group:"OTHER_COMPANY" }
];
const fields = ["system","client","ledger","company","fiscalYear","document","item"];
function key(r) {
  assert(fields.every(f => typeof r[f] === "string" && r[f].length > 0), "INVALID_KEY");
  return JSON.stringify(fields.map(f => r[f]));
}
function inScope(r) {
  return r.system === "LAB_S4" && r.client === "100" && r.ledger === "0L" &&
    r.company === "VN10" && r.fiscalYear === "2026" &&
    r.date >= "2026-12-01" && r.date < "2027-01-01";
}
function dimensionGate(dim) {
  const seen = new Set();
  for (const d of dim) {
    assert(typeof d.company === "string" && typeof d.center === "string", "BAD_DIM_KEY");
    const k = JSON.stringify([d.company,d.center]);
    assert(!seen.has(k), "DUPLICATE_DIMENSION"); seen.add(k);
    assert(typeof d.group === "string" && d.group.length > 0, "BAD_GROUP");
  }
}
function transform(source, dim) {
  dimensionGate(dim);
  const seen = new Set();
  return source.filter(inScope).map(r => {
    const k = key(r);
    assert(!seen.has(k), "DUPLICATE_FACT"); seen.add(k);
    assert(["VND","USD"].includes(r.currency), "BAD_CURRENCY");
    assert(Number.isSafeInteger(r.signedMinor), "BAD_AMOUNT");
    const d = dim.find(d => d.company === r.company && d.center === r.center);
    return { ...r, costGroup:d ? d.group : "UNASSIGNED" };
  });
}
// Oracle nhập riêng: document, item, date, currency, minor, center, group.
const expected0 = [
  ["000001","001","2026-12-01","VND",1200000,"A","OPERATIONS"],
  ["000002","001","2026-12-02","VND",-200000,"B","SALES"],
  ["000003","001","2026-12-03","USD",12500,"A","OPERATIONS"],
  ["000004","001","2026-12-04","USD",-500,"A","OPERATIONS"],
  ["000005","001","2026-12-05","VND",0,null,"UNASSIGNED"],
  ["000006","001","2026-12-06","VND",300000,"B","SALES"]
];
const expected1 = [
  ["000001","001","2026-12-01","VND",1200000,"A","OPERATIONS"],
  ["000002","001","2026-12-02","VND",-250000,"B","SALES"],
  ["000003","001","2026-12-03","USD",13000,"A","OPERATIONS"],
  ["000004","001","2026-12-04","USD",-500,"A","OPERATIONS"],
  ["000005","001","2026-12-05","VND",0,null,"UNASSIGNED"],
  ["000009","001","2026-12-09","VND",75000,"A","OPERATIONS"]
];
const payload = r => [r.document,r.item,r.date,r.currency,r.signedMinor,r.center,r.costGroup];
const canon = a => JSON.stringify(a.map(x=>JSON.stringify(x)).sort());
function expectRows(rows, oracle) {
  assert(rows.every(inScope), "OUTPUT_OUTSIDE_SCOPE");
  assert(new Set(rows.map(key)).size === rows.length, "OUTPUT_DUPLICATE");
  assert(canon(rows.map(payload)) === canon(oracle), "OUTPUT_NOT_ORACLE");
}
function totals(rows) {
  const t = { VND:0, USD:0 };
  for (const r of rows) {
    assert(Object.hasOwn(t,r.currency), "UNKNOWN_CURRENCY");
    assert(Number.isSafeInteger(r.signedMinor), "UNSAFE_AMOUNT");
    t[r.currency] += r.signedMinor;
    assert(Number.isSafeInteger(t[r.currency]), "SUM_OVERFLOW");
  }
  return t;
}
function groups(rows) {
  const t = {};
  for (const r of rows) {
    const k = `${r.currency}/${r.costGroup}`;
    const a = t[k] ??= { rows:0, minor:0 };
    a.rows++; a.minor += r.signedMinor;
  }
  return t;
}
function compare(expected, actual) {
  const e = new Map(expected.map(r => [key(r),r]));
  const a = new Map(actual.map(r => [key(r),r]));
  return {
    missing:[...e.keys()].filter(k=>!a.has(k)).length,
    extra:[...a.keys()].filter(k=>!e.has(k)).length,
    mismatched:[...e.keys()].filter(k=>a.has(k) &&
      JSON.stringify(payload(e.get(k))) !== JSON.stringify(payload(a.get(k)))).length,
    duplicateCopies:actual.length-a.size
  };
}
const s0 = transform(source0,centers);
const s1 = transform(source1,centers);
expectRows(s0,expected0); expectRows(s1,expected1);
assert(source0.length === 8 && source1.length === 8, "SOURCE_COUNTS");
assert(s0.length === 6 && s1.length === 6, "SELECTED_COUNTS");
assert(JSON.stringify(totals(s0)) === '{"VND":1300000,"USD":12000}', "S0_TOTALS");
assert(JSON.stringify(totals(s1)) === '{"VND":1025000,"USD":12500}', "S1_TOTALS");
assert(groups(s0)["VND/SALES"].minor === 100000, "S0_SALES");
assert(groups(s1)["VND/OPERATIONS"].minor === 1275000, "S1_OPERATIONS");
assert(groups(s1)["VND/SALES"].minor === -250000, "S1_SALES");
assert(groups(s1)["VND/UNASSIGNED"].rows === 1, "ZERO_ROW_MUST_REMAIN");
const cached0 = clone(s0), flowTarget0 = clone(s0);
const staleDiff = compare(s1,cached0);
assert(JSON.stringify(staleDiff) === '{"missing":1,"extra":1,"mismatched":2,"duplicateCopies":0}', "STALE_DIFF");
assert(canon(flowTarget0.map(payload)) !== canon(s1.map(payload)), "OLD_TARGET_IS_NOT_S1");
// Mô hình upsert bằng Map: chỉ minh họa thiếu bước xử lý khóa vắng nguồn.
const upsert = new Map(flowTarget0.map(r => [key(r),clone(r)]));
for (const r of s1) upsert.set(key(r),clone(r));
const naiveTarget = [...upsert.values()];
assert(naiveTarget.length === 7, "UPSERT_RETAINS_J06");
assert(totals(naiveTarget).VND === 1325000, "UPSERT_VND");
assert(totals(naiveTarget).USD === 12500, "UPSERT_USD");
assert(compare(s1,naiveTarget).extra === 1, "UPSERT_EXTRA_KEY");
const appended = [...clone(s0),...clone(s1)];
assert(appended.length === 12 && compare(s1,appended).duplicateCopies === 5, "APPEND_DUPLICATES");
assert(totals(appended).VND === 2325000 && totals(appended).USD === 24500, "APPEND_TOTALS");
const innerOnly = s0.filter(r => r.costGroup !== "UNASSIGNED");
assert(innerOnly.length === 5 && totals(innerOnly).VND === totals(s0).VND, "ZERO_LOSS_SAME_TOTAL");
assert(compare(s0,innerOnly).missing === 1, "ZERO_LOSS_KEY_GATE");
function mustThrow(fn, message) {
  let got = ""; try { fn(); } catch (e) { got = e.message; }
  assert(got === message, `EXPECTED_${message}_GOT_${got}`);
}
mustThrow(()=>transform(source0,[...centers,{company:"VN10",center:"A",group:"ALT"}]), "DUPLICATE_DIMENSION");
mustThrow(()=>transform([...source0,clone(source0[0])],centers), "DUPLICATE_FACT");
mustThrow(()=>transform(source0.map(r=>r.id==="J01"?{...r,item:null}:r),centers), "INVALID_KEY");
mustThrow(()=>transform(source0.map(r=>r.id==="J01"?{...r,currency:null}:r),centers), "BAD_CURRENCY");
mustThrow(()=>transform(source0.map(r=>r.id==="J01"?{...r,signedMinor:NaN}:r),centers), "BAD_AMOUNT");
const signWrong = s0.map(r=>r.id==="J02"?{...r,signedMinor:200000}:r);
assert(compare(s0,signWrong).mismatched === 1 && totals(signWrong).VND === 1700000, "SIGN_ERROR");
const before = canon(s0.map(payload));
transform(source1,centers);
assert(canon(s0.map(payload)) === before, "FUNCTION_MUST_NOT_MUTATE_S0");
console.log("S0", s0.length, JSON.stringify(totals(s0)));
console.log("S1", s1.length, JSON.stringify(totals(s1)));
console.log("S1_vs_cached0", JSON.stringify(staleDiff));
console.log("naive_upsert", naiveTarget.length, JSON.stringify(totals(naiveTarget)));
console.log("ALL_SYNTHETIC_ASSERTIONS_PASSED");
```

### 7.1 Đầu ra kỳ vọng

```text
S0 6 {"VND":1300000,"USD":12000}
S1 6 {"VND":1025000,"USD":12500}
S1_vs_cached0 {"missing":1,"extra":1,"mismatched":2,"duplicateCopies":0}
naive_upsert 7 {"VND":1325000,"USD":12500}
ALL_SYNTHETIC_ASSERTIONS_PASSED
```

Ý nghĩa của bốn dòng đầu:

- Hai phương án logic cùng trả sáu dòng vẫn phải chứng minh đúng payload và đúng cut; count không phân biệt S0/S1.
- Cache/target S0 không “sai thuật toán” chỉ vì nguồn hiện ở S1. Nó sai **nếu bị công bố là S1 hoặc không đạt hợp đồng độ mới**.
- Naive upsert đã sửa J02/J03 và thêm J09 nhưng chưa loại J06: thừa một khóa và thừa VND 300000 so với S1.
- Dòng `ALL_SYNTHETIC_ASSERTIONS_PASSED` chỉ xác nhận oracle và các ca âm của mô hình, không chứng nhận một SAP view, SQL query hay transformation flow thật.

### 7.2 Những gì bộ kiểm chưa chứng minh

Bộ kiểm không xác minh tính hợp lệ SQL trên SAP, optimizer, kiểu DECIMAL thật, data access control, đồng thời nhiều writer, transaction isolation, khả năng khôi phục target, delta/watermark, hay lịch chạy. Nó không đo memory, thời gian truy vấn hoặc chi phí tính toán. Mốc S0/S1 là nhãn có dữ kiện đầy đủ của bài; nguồn thực tế có thể không cung cấp snapshot nhất quán và cần một thiết kế khác.

Đừng chuyển `Map` upsert thành lời khuyên triển khai cho mọi flow. Chính xác hơn, nó chứng minh một phản ví dụ: “chỉ ghi các khóa hiện diện mới” không đủ để đảm bảo target bằng một tập nguồn mới có khóa biến mất. Cơ chế sản phẩm phải được kiểm riêng.

## 8. Sản phẩm mẫu: biên bản lựa chọn cho tình huống

**Kịch bản đầu-cuối:** Nhận hai trạng thái S0/S1 và danh mục ở mục 4 → chốt hợp đồng scope/grain/quyền → dựng hai biểu diễn logic ở mục 5 → kiểm cùng oracle mục 7 → chọn phương án ở mục 8.1 → lập hồ sơ DESIGN-ONLY mục 8.3. Đầu ra đầy đủ là phiếu lựa chọn, bốn lý do thiết kế, kết quả mong đợi theo cut và các cổng nghiệm thu dưới đây; không phải một object đã deploy. Nếu yêu cầu chuyển sang batch được công bố, đi nhánh mục 8.2 thay vì tự bật persistence hoặc phát lệnh nạp.

### 8.1 Đề xuất ban đầu

Với phạm vi hiện tại là enrich sáu dòng ở một cut, nhóm muốn dễ rà soát từng node và chưa có yêu cầu target riêng: **chọn graphical view virtual làm phương án khởi đầu**. SQL view là phương án tương đương hợp lý nếu nhóm ưu tiên review mã và có người bảo trì; hai cách đều phải qua cùng oracle.

Chưa có số đo tải nên chưa đề xuất persistence như một biện pháp bắt buộc. Chưa có yêu cầu batch table và chủ vận hành nên chưa chọn transformation flow chỉ để chạy một phép join. Đây là quyết định của tình huống, không phải xếp hạng sản phẩm.

| Quyết định | Vì sao | Bằng chứng phải bàn giao |
|---|---|---|
| Giữ lớp chi tiết trước lớp tổng | Cần tìm khóa thiếu và dòng 0; tổng tiền có thể che lỗi | Sáu khóa, payload theo oracle và các nhóm currency/cost group |
| Left join trên company/center | Cùng mã center có thể thuộc nhiều company; thiếu match vẫn giữ journal item | Danh mục duy nhất, J05 còn với UNASSIGNED |
| Chưa materialize khi chưa có lý do được đo | Tránh thêm storage, lịch và trạng thái cũ mà không giải quyết nhu cầu | Ghi rõ chưa đo runtime; điều kiện xem lại khi tải/độ mới thay đổi |
| Tách mã cut khỏi tên object | Cùng view hoặc target có thể phục vụ dữ liệu ở mốc khác nhau | S0/S1, quy tắc và readback có liên kết |

### 8.2 Nhánh yêu cầu mới: batch được công bố

Nếu nhóm bổ sung yêu cầu “consumer chỉ được thấy batch đã đối chiếu” thì **chưa đủ** để nói cứ dùng flow là xong. Cần thiết kế ranh giới công bố và hành vi khi lỗi, không giả định target bị ghi một phần sẽ tự ẩn.

Phương án cần đánh giá là transformation flow tạo kết quả ở target được phép, có hợp đồng khóa/scope và bằng chứng run, sau đó có bước nghiệm thu và cơ chế consumer đọc batch đã duyệt. Việc lựa chọn target tách biệt, batch ID hay lớp công bố cụ thể cần thiết kế theo khả năng được hỗ trợ và quyền hợp lệ. Bài không thực hiện các thay đổi đó.

Nếu chỉ cần giảm tính toán lặp và chấp nhận refresh, persistence của view có thể là phương án ít thay đổi hợp đồng hơn. Nếu cần tái lập nhiều ngày lịch sử, cả persistence lẫn target hiện hành đều chưa tự đáp ứng. Phải hỏi rõ kết quả nào cần giữ và trong bao lâu trước khi xây thêm.

### 8.3 Mẫu hồ sơ không bịa bằng chứng runtime

```text
Decision: LAB-TRANSFORM-CHOICE-01 / DESIGN-ONLY
Scope: LAB_S4 / 100 / 0L / VN10 / 2026 / posting month 2026-12
Source and reference: synthetic local-table fixtures S0 or S1
Detail key: system+client+ledger+company+fiscalYear+document+item
Logic: scoped filter; unique company+center reference; left join;
       UNASSIGNED fallback; preserve signedMinor and currency
Initial choice: standalone graphical view, virtual access
Alternative: SQL view with the same contract and independent oracle
S0 expected: 6 keys; VND 1300000; USD 12000 minor
S1 expected: 6 keys; VND 1025000; USD 12500 minor
Persistence/flow: not selected without a separate measured or batch need
Evidence: synthetic assertions only; source capability must be checked
SAP runtime / performance / authorization: NOT EXECUTED / NOT MEASURED
Publication: no consumer release claimed
Review trigger: workload, freshness, source type, audit or batch requirement changes
```

### 8.4 Tiêu chí chấp nhận và nhánh không đủ bằng chứng

| Given — Dữ kiện | When — Phép kiểm | Then — Kết luận cho sản phẩm mẫu |
|---|---|---|
| Nguồn local, danh mục và quyền phù hợp giả định của S0 | Đối chiếu chi tiết với expected0 | Sáu khóa; VND1300000, USD12000 minor; giữ J05 và UNASSIGNED |
| Cùng hợp đồng, nguồn chuyển sang S1 | Đối chiếu với expected1, không tái dùng S0 làm chuẩn | Sáu khóa; J09 thay J06; J02/J03 đổi payload; VND1025000, USD12500 minor |
| Consumer yêu cầu S1 nhưng persistence/target còn S0 | So hai phía tập khóa, payload và mốc phục vụ | HOLD cổng S1; thiếu J09, thừa J06, hai payload sai; chưa kết luận trình soạn thảo sai |
| Target chỉ upsert các khóa S1 lên S0 trong mô hình | So readback với S1 | HOLD: bảy khóa và J06 còn thừa; không xử lý bằng cách đổi graphical sang SQL |
| Danh mục trùng hoặc thiếu bằng chứng nguồn/quyền bắt buộc | Kiểm eligibility và tính duy nhất trước lựa chọn | HOLD/UNVERIFIED đúng phần chưa chứng minh; không DISTINCT để che fan-out, không bỏ DAC |

Với các giả định đã cho, có thể ghi **PASS cho phép tính và tính nhất quán của thiết kế trong fixture**. Phần SAP runtime, hiệu năng, quyền consumer và cơ chế công bố vẫn **chưa kiểm chứng**. Người rà soát giữ riêng hai kết luận này và không biến phiếu DESIGN-ONLY thành giấy nghiệm thu vận hành.

## Lỗi thường gặp và cách sửa

| Sai lầm | Dấu hiệu trong tình huống | Hệ quả | Cách sửa hoặc cổng giữ lại |
|---|---|---|---|
| Chọn bằng thói quen SQL/low-code | Không có grain/cut trong phiếu | Khó nghiệm thu dù object deploy được | Chốt hợp đồng trước, dùng cùng oracle cho cả hai cách |
| Coi view virtual luôn mới nhất từ SAP | Chỉ biết local source là S1 | Bỏ qua độ trễ từ SAP tới local | Thu mốc nguồn và bàn giao; phần chưa biết ghi UNKNOWN |
| Coi persistence là nhật ký bất biến | Chỉ lưu một tên view | Không tái lập được báo cáo cũ | Thiết kế lưu giữ và phiên bản, không dựa vào persistence hiện hành |
| Chỉ so count sáu với sáu | S0/S1 đều sáu dòng | Không phát hiện J06/J09 và sửa payload | So khóa hai phía và payload tại cùng cut |
| Inner join để tránh null | J05 biến mất nhưng tổng vẫn khớp | Thiếu một journal item hợp lệ | Left join theo hợp đồng, giữ UNASSIGNED và kiểm số dòng 0 |
| Join center không có company | A của VN20 tham gia VN10 | Nhân dòng hoặc phân loại sai | Khóa join đầy đủ; kiểm danh mục duy nhất đúng phạm vi |
| DISTINCT để chữa fan-out | Count có vẻ giảm | Che nguồn tham chiếu lỗi hoặc gộp hai dòng hợp lệ | HOLD khi trùng danh mục; sửa theo chủ dữ liệu rồi kiểm lại |
| Cộng VND với USD | Một tổng duy nhất 1312000 ở S0 | Tổng không có đơn vị có nghĩa | Tách currency/minor units; chỉ quy đổi theo hợp đồng tỷ giá riêng |
| Initial Only được hiểu là thay toàn bộ | Target sau upsert có bảy khóa | J06 còn dù S1 không có | Kiểm load settings và readback; không tự xóa target |
| Giữ nguyên target key khi đổi grain | Output tổng vẫn gán khóa journal item | Mapping/khóa sai hoặc ghi đè kết quả | Định nghĩa khóa theo grain output trước khi nạp |
| Nguồn view bị hạn chế thì bỏ DAC | Thiếu khả năng nguồn cho flow | Vi phạm ranh giới dữ liệu | Không bỏ bảo vệ; yêu cầu nguồn phù hợp được phê duyệt |
| Tuyên bố flow nhanh hơn từ fixture nhỏ | Chỉ có thời gian tính mảng | Quyết định storage/tải không có cơ sở | Đo trên sandbox được phép với workload đại diện, ghi giới hạn |

## Bài thực hành

Chỉ tính tay hoặc chạy oracle tổng hợp. Không cần SAP tenant và không phát lệnh ghi dữ liệu thật. Các ca độc lập, không cộng dồn thay đổi giữa các bài trừ khi đề nói rõ.

### Bài 1. Chọn phương án và nêu điều kiện xem lại

**Đầu vào:** Nguồn local đã đủ cut; logic filter/left join đơn giản; nhóm quen sơ đồ; chưa có đo tải; consumer cần kết quả hiện hành, không cần target batch.

**Đầu ra:** Chọn phương án khởi đầu, một phương án thay thế, ba lý do, hai kiểm soát bắt buộc và hai điều kiện làm xem lại lựa chọn. Không dùng lập luận “luôn nhanh hơn”.

### Bài 2. Kiểm một join loại dòng 0

**Đầu vào:** S0, nhưng người thiết kế đổi thành inner join và loại dòng không có danh mục.

**Đầu ra:** Số dòng còn lại, khóa bị thiếu, tổng VND/USD và kết luận. Nêu phép kiểm phát hiện lỗi dù tổng tiền không đổi.

### Bài 3. Giải thích kết quả cũ

**Đầu vào:** Lúc 01:06Z, local source đã chứng nhận S1; view virtual cho S1, persistence và target vẫn giữ S0. Chưa có mốc nguồn SAP gốc. Consumer yêu cầu S1.

**Đầu ra:** So khóa/payload, chênh lệch tổng theo currency, chuyển giờ sang UTC+7, và ba câu kết luận tách “logic”, “độ mới local” và “độ mới so SAP”. Không nói đã chạy refresh.

### Bài 4. Target chỉ được upsert

**Đầu vào:** Trong mô hình mảng, target khởi đầu là S0; chỉ upsert các khóa của S1, không xử lý khóa vắng nguồn.

**Đầu ra:** Số khóa, dòng thừa, tổng VND/USD và sai lệch so với S1. Nêu vì sao đổi graphical thành SQL không tự giải quyết lỗi. Ghi thêm bằng chứng cần có trước khi quyết định cách xử lý target thật.

### Bài 5. Danh mục không duy nhất và sai phạm vi

**Đầu vào:** Ca A thêm một dòng VN10/A có group ALT vào danh mục. Ca B giữ danh mục gốc nhưng chỉ join theo center, không dùng company. Hai ca độc lập, source là S0.

**Đầu ra:** Với mỗi ca, chỉ ra cổng phải HOLD. Nếu bỏ qua cổng và cho tất cả match sinh dòng, tính số dòng và tổng theo currency. Không sửa bằng DISTINCT hoặc xóa dữ liệu tham chiếu tự động.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

**Bài 1.** Graphical view virtual là khởi đầu hợp lý: logic nhìn rõ, hợp năng lực nhóm và chưa có nhu cầu lưu kết quả. SQL view tương đương nếu có người bảo trì và cùng hợp đồng. Bắt buộc kiểm khóa/payload cùng cut và tính duy nhất danh mục/giữ dòng 0. Xem lại khi tải được đo không đáp ứng, khi cần batch/audit/độ mới khác hoặc khi nguồn/space/quyền thay đổi. Không có số đo thì không kết luận hiệu năng.

**Bài 2.** Còn năm dòng, thiếu J05/document 000005/item001. VND vẫn 1300000, USD vẫn 12000 minor. FAIL tính đầy đủ theo hợp đồng dù tổng khớp. Anti-join/tập khóa kỳ vọng và count riêng UNASSIGNED/dòng 0 phát hiện lỗi.

**Bài 3.** So S1 mong đợi với S0 quan sát: thiếu J09, thừa J06, J02/J03 sai payload; không trùng khóa. S0 cao hơn S1 VND 275000 và thấp hơn USD 500 cent. 01:06Z là 08:06+07:00. Chưa có bằng chứng hai triển khai khác logic vì đang khác cut; persistence/target chưa đáp ứng yêu cầu S1; độ mới so SAP nguồn gốc UNKNOWN. Phải có readback sau cập nhật phù hợp, không chỉ lịch.

**Bài 4.** Bảy khóa, thừa J06=VND300000; tổng VND1325000, USD12500. So S1: VND cao300000, USD không lệch. Đây là hợp đồng nạp/trạng thái target, không do trình soạn thảo. Cần scope/grain/key target, load settings thực tế, ngữ nghĩa khóa vắng, cơ chế xử lý được hỗ trợ, quyền, phương án bảo vệ/phục hồi, run và readback cùng cut; không tự xóa target.

**Bài 5.** Ca A HOLD vì duplicate company/center VN10/A. Nếu bỏ cổng, ba dòng A nhân đôi nên chín dòng; VND2500000, USD24000 minor. Ca B HOLD vì điều kiện join không đủ company; A của VN20 tạo thêm match cho ba dòng A của VN10. Cũng chín dòng, VND2500000, USD24000 minor nhưng nguyên nhân khác. Số tiền bằng nhau giữa hai ca sai không chứng minh cùng nguyên nhân. Cần cổng metadata/khóa join và phân tích match theo từng khóa.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời bảy câu sau trước khi mở đáp án. Đây là các cổng khái niệm và giới hạn bằng chứng, không phải yêu cầu thực hiện thay đổi trên SAP.

1. Tôi đã chọn **cách viết logic** hay **cách lưu/phục vụ kết quả**? Có đang trộn hai trục không?
2. Nếu chuyển graphical sang SQL, tập khóa và payload ở cùng cut được chứng minh tương đương bằng gì?
3. Nếu bật persistence, consumer có thể đọc dữ liệu cũ nào khi chưa refresh thành công? Hợp đồng có chấp nhận không?
4. Nếu chọn flow, target có primary key đúng grain không và dữ liệu vắng nguồn được giải quyết theo cơ chế nào?
5. Nếu cần nguồn bị hạn chế, có đang định bỏ lớp bảo vệ chỉ để mô hình chạy không?
6. Nếu có hai dòng cùng số tiền, khóa đầy đủ có giữ chúng độc lập không? Nếu có một dòng 0, nó có biến mất mà tổng vẫn đúng không?
7. Tôi đang có bằng chứng SAP runtime hay chỉ có mô phỏng và bản thiết kế? Những phần chưa kiểm đã được ghi đúng chưa?

Câu trả lời chưa rõ là một yêu cầu bổ sung bằng chứng, không phải lý do bịa ID run, benchmark hoặc tình trạng deploy.

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Graphical/SQL là cách biểu diễn logic; virtual/persistence/target là cách phục vụ và giữ trạng thái. Flow còn có graphical hoặc SQL view transform bên trong. Trộn hai trục sẽ bỏ sót trách nhiệm refresh, target và độ mới dù cách viết logic đã được chọn.

**Câu 2.** Cần cùng scope, cut, phiên bản danh mục, quyền và hợp đồng output; kiểm khóa hai phía, payload, duplicate và tổng theo từng currency. Cú pháp hợp lệ, cùng count hay SQL sinh ra nhìn giống nhau đều chưa chứng minh dữ liệu tương đương.

**Câu 3.** Consumer có thể vẫn đọc persistence ở cut trước trong khi dữ liệu mới chưa được refresh thành công. Phải ghi cut thực sự được phục vụ và đánh giá với hợp đồng; nếu consumer đòi S1 mà chỉ có S0 thì HOLD độ mới, không tự gọi đó là lỗi công thức.

**Câu 4.** Primary key phải phù hợp grain output và mapping phải bảo toàn khóa/kiểu. Cần xác minh load settings và ngữ nghĩa dữ liệu vắng nguồn; upsert của các khóa mới không tự loại J06. Không có bằng chứng thì chưa chứng nhận target là snapshot S1 và không tự xóa dữ liệu thật.

**Câu 5.** Không bỏ DAC, mở rộng quyền hay dùng object nội bộ để vượt giới hạn. Ghi phương án chưa đủ điều kiện và yêu cầu một nguồn được chủ dữ liệu phê duyệt vẫn giữ ranh giới chia sẻ; việc có thể mô tả phép join không tạo quyền truy cập.

**Câu 6.** Hai dòng cùng tiền vẫn là hai journal item nếu khóa đầy đủ khác nhau; không gộp chỉ theo amount hoặc dùng DISTINCT tùy tiện. Dòng J05 bằng 0 không ảnh hưởng tổng nhưng phải còn theo hợp đồng; so tập khóa và count chi tiết mới phát hiện mất dòng.

**Câu 7.** Bài có oracle trong bộ nhớ và hồ sơ DESIGN-ONLY, không có run, benchmark hoặc kiểm quyền SAP thật. Phải ghi NOT EXECUTED/NOT MEASURED và những bằng chứng còn thiếu; kết quả mô phỏng không chứng nhận một object đã deploy hoặc một batch đã công bố.

</details>

## Checklist nghiệm thu

- [ ] Phiếu tách rõ cách viết logic với cách phục vụ/lưu kết quả; flow không bị hiểu là đối lập với SQL.
- [ ] Đã ghi source type, standard space/HANA và các điều kiện hỗ trợ; không suy sang file space/Spark.
- [ ] Scope đủ system/client/ledger/company/năm/kỳ; document/item giữ dạng chuỗi và đủ bảy thành phần khóa.
- [ ] Có cùng cut và phiên bản danh mục khi so hai cách triển khai; không lấy thời gian refresh thay mốc nguồn.
- [ ] Danh mục duy nhất theo company/center; trùng hoặc sai phạm vi join giữ HOLD thay vì DISTINCT chữa cháy.
- [ ] Left join giữ J05 và UNASSIGNED; số dòng 0 và tập khóa được kiểm riêng khỏi tổng tiền.
- [ ] Dấu nguồn được giữ nguyên; VND và USD minor được đối chiếu riêng, không trộn đơn vị.
- [ ] S0/S1 khớp oracle theo khóa/payload và tổng; cùng sáu dòng không bị dùng làm bằng chứng duy nhất.
- [ ] Persistence có bằng chứng cut/refresh/readback phù hợp; không được coi mặc nhiên là lịch sử bất biến.
- [ ] Nếu chọn flow, grain/key/mapping/load settings, replay và khóa vắng nguồn có hợp đồng được phép; chưa có thì HOLD.
- [ ] Nguồn/quyền/consumer và cơ chế công bố được kiểm riêng; không bỏ DAC hoặc chia sẻ object nội bộ để làm phương án hợp lệ.
- [ ] Hồ sơ ghi DESIGN-ONLY, giới hạn oracle, chưa chạy/đo SAP và điều kiện xem lại; không có bí mật hay dữ liệu cá nhân.

## Tài liệu tham khảo

Nguồn SAP chính thức được đối chiếu ngày **17/12/2026**. Tài liệu cloud có thể thay đổi; khi triển khai cần xác minh release, storage type, nguồn, input parameters, quyền và giới hạn cụ thể. Fixture, ma trận quyết định và oracle trong bài là thiết kế học tập, không phải tính năng tự động của SAP.

1. [Creating a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-graphical-view-27efb47.md): trình soạn thảo sơ đồ và các phép biến đổi.
2. [Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md): SQL/SQLScript, output và giới hạn của editor.
3. [Persisting and Monitoring Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisting-and-monitoring-views-9af04c9.md): virtual access, persistence, refresh và trạng thái dữ liệu.
4. [Creating a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md): nguồn/đích, vòng đời run, điều kiện hỗ trợ.
5. [Create or Add a Target Table to a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md): target mapping, primary key, upsert và Delete All Before Loading.
6. [Create an SQL View in a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md): SQL view transform, tham số và vòng đời cùng flow.
7. [Create a Graphical View in a Transformation Flow](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/create-a-graphical-view-in-a-transformation-flow-c65e37c.md): graphical transform và các điều kiện theo nguồn/load type.
8. [Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md): metric của run để bổ sung bằng chứng vận hành, không thay đối chiếu nghiệp vụ.
