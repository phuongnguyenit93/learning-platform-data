# Tạo task chain theo phụ thuộc nạp và biến đổi

> **Trọng tâm bài học:** Task chain phải biểu diễn đủ các đầu vào bắt buộc trước khi biến đổi, nhưng trạng thái thành công kỹ thuật chưa chứng minh candidate đủ và đúng dữ liệu. **Nguyên tắc cốt lõi:** Chốt phụ thuộc, manifest và phạm vi bằng chứng trước; chỉ đề nghị sử dụng khi khóa, payload, từng currency và điều kiện runtime cùng được kiểm, không dùng nhãn xanh thay chữ ký dữ liệu.

## Mục tiêu học tập

- Phân biệt phụ thuộc thực thi, phụ thuộc dữ liệu và quyết định phát hành của một sản phẩm.
- Thiết kế graph H/I/M hội tụ đúng ALL, tách điều kiện nhánh song song khỏi task port Success, Error hoặc Any.
- Tính thời gian lý thuyết, số dòng, tập khóa và tổng riêng currency của các ca đầy đủ, partial và retry.
- Kiểm chứng context, thứ tự tiền nhiệm, input còn đúng ảnh và payload bằng expected độc lập.
- Phát hiện lost-zero, master cũ, writer giao nhau và replay dù count hoặc tổng tiền vẫn khớp.
- Lập hồ sơ PASS/HOLD/UNKNOWN có owner, điều kiện kiểm lại và giới hạn chưa kiểm SAP runtime.

Một bảng dòng chứng từ đã nạp xong chưa đủ để chạy biến đổi nếu bảng đầu chứng từ còn thiếu hoặc danh mục dùng để phân nhóm vẫn thuộc ảnh cũ. Ngược lại, nối mọi việc thành một hàng dài có thể làm thời gian chờ tăng mà không thêm bằng chứng đúng dữ liệu. Thiết kế task chain bắt đầu từ câu hỏi **tác vụ nào thật sự cần đầu ra nào**, không bắt đầu từ thứ tự các biểu tượng xuất hiện trong Repository.

Bài thuộc chương **Quyền và tác vụ Datasphere**, module **SAP_DATA_ANALYTICS**. Phạm vi là thiết kế điều phối nạp và biến đổi phục vụ một sản phẩm dữ liệu có thể đối chiếu từ chứng từ SAP. Sản phẩm cuối là bản thiết kế task chain, hợp đồng đầu ra của từng nhánh và hồ sơ quyết định dùng dữ liệu; không phải một lịch chạy đã được kích hoạt.

**Ranh giới thực hành:** Mọi object, chứng từ, snapshot, người phụ trách, thời gian và log trong bài đều là tổng hợp. JavaScript chỉ xử lý hằng số, mảng và Map trong bộ nhớ; không có network, kết nối SAP, API điều phối, timer, lệnh SQL, ghi cơ sở dữ liệu hay gửi thông báo. Các bước giao diện là blueprint cho một môi trường được cấp quyền, không phải yêu cầu chạy hoặc triển khai thật. Không đưa token, mật khẩu, dữ liệu cá nhân hay log thật vào bài tập.

## 1. Chốt ba loại phụ thuộc trước khi vẽ chain

### 1.1 Phụ thuộc thực thi không đồng nghĩa phụ thuộc dữ liệu đã được chứng minh

Xét sản phẩm `SYN_SALES_C17`: chi tiết chứng từ đã làm giàu vùng tổ chức, tại manifest `C17`, để phân tích tháng 11/2026. Muốn tạo sản phẩm này cần:

- Đầu chứng từ xác định đúng ngày và phạm vi công ty.
- Dòng chứng từ giữ đủ khóa, dấu tiền, currency và center nguồn.
- Danh mục center xác định đúng vùng theo snapshot được hợp đồng chỉ định.
- Biến đổi ghép đúng các ảnh trên, không mất dòng hoặc nhân tiền.
- Một phép đối chiếu độc lập trước khi đề nghị cho consumer dùng candidate.

Có ba câu hỏi khác nhau:

| Loại phụ thuộc | Câu hỏi phải trả lời | Bằng chứng của tình huống |
|---|---|---|
| Thực thi | Tác vụ trước đã kết thúc theo điều kiện cổng nối chưa? | Trạng thái và thời điểm của đúng child run |
| Dữ liệu | Đầu ra có đủ, đúng ảnh, đúng phiên bản và có thể đọc lại không? | Manifest, tập khóa/payload và kiểm soát theo currency |
| Phát hành | Ai được dùng phiên bản nào sau khi mọi cổng bắt buộc đạt? | Hồ sơ chấp thuận trong phạm vi được duyệt; bài chỉ mô phỏng |

Mũi tên trong task chain giải quyết việc điều phối. Nó không tự xác nhận rằng hai bảng đã có một snapshot giao dịch nhất quán xuyên nguồn. Một object cùng tên cũng không cho biết đang chứa ảnh C16 hay C17. Vì vậy, tên object, root run ID, child run ID và **data cut** phải được nối lại bằng bằng chứng thay vì coi chúng là một định danh duy nhất.

### 1.2 Phụ thuộc độc lập mới được chạy song song

Ba đầu vào H, I và M của lab có thể chuẩn bị độc lập: chúng đọc các ảnh tổng hợp cố định đã được cung cấp, không ghi vào đích của nhau. Tác vụ F cần cả ba. Tác vụ S tạo một candidate phục vụ kiểm tra từ F, chưa thay consumer hiện hành. Cổng Q kiểm dữ liệu và hồ sơ sau S; quyết định P chỉ được lập nếu Q đạt.

Đây là **đồ thị hợp đồng lab**, không phải tuyên bố rằng Q hoặc P là loại task dựng sẵn trong SAP Datasphere:

```text
H: đầu chứng từ ─┐
I: dòng chứng từ ├─ ALL thành công ─ F: biến đổi ─ S: candidate ─ Q: kiểm chứng ─ P: đề nghị dùng
M: danh mục ────┘                                               │
                                                                └─ HOLD: giữ bằng chứng
```



Sơ đồ dưới tách cổng dữ liệu khỏi điều kiện hoàn tất native. Các node Q/P và kết luận HOLD vẫn là quy tắc lab; đường đi không tự tạo task SAP hay thực hiện công bố:

```mermaid
flowchart TD
    A["Chốt C17 rule và output cần giao"] --> H["H: chuẩn bị H17"]
    A --> I["I: chuẩn bị I17"]
    A --> M["M: chuẩn bị M17"]
    H --> J["Hội tụ ALL ba đầu vào bắt buộc"]
    I --> J
    M --> J
    J --> B{"Đúng ảnh và đầu vào còn ổn định?"}
    B -- Chưa --> X["HOLD hoặc UNKNOWN và giữ bằng chứng"]
    B -- Có --> F["F: biến đổi theo RULE_SALES_3"]
    F --> S["S: candidate đọc lại được"]
    S --> Q["Q: so expected và hồ sơ độc lập"]
    Q --> D{"Đủ khóa payload currency và context?"}
    D -- Không --> X
    D -- Có --> P["P: phiếu đề nghị dùng đúng phạm vi"]
    P --> R["Giữ cổng runtime và phê duyệt thực tế riêng"]
```

Trong triển khai thật, H/I/M/F/S phải được ánh xạ sang object/activity được sản phẩm hỗ trợ. Q có thể là một quy trình kiểm chứng bên ngoài chain; chỉ khi tổ chức có cơ chế kiểm được duyệt và được hỗ trợ mới thiết kế tích hợp tương ứng. P trong bài là **phiếu quyết định**, không phải lệnh publish. Không thêm một task tên “Quality Gate” lên hình rồi mặc nhiên cho rằng SAP đã cung cấp toàn bộ phép đối chiếu đó.

### 1.3 Khóa bản nạp logic, không khóa vào một lần bấm Run

Hợp đồng lab dùng các trường sau:

| Trường | Giá trị | Ý nghĩa |
|---|---|---|
| Product | `SYN_SALES_C17` | Sản phẩm cần kiểm |
| Data manifest | `C17` | Bộ ảnh logic cố định của tình huống |
| Header snapshot | `H17` | Đầu chứng từ trong manifest |
| Item snapshot | `I17` | Dòng chứng từ trong manifest |
| Master snapshot | `M17` | Center/vùng được chốt cho sản phẩm |
| Transform rule | `RULE_SALES_3` | Quy tắc làm giàu của lab |
| Definition | `DEF_CHAIN_7` | Bản thiết kế điều phối được dùng trong hồ sơ |
| Logical batch | `B_C17` | Công việc cần hoàn tất, không đổi khi thử lại cùng ảnh |
| Attempt | `A1`, sau đó có thể `A2` | Lần thử của mô hình, không phải khóa chứng từ |
| Consumer state ban đầu | `C16_CERTIFIED` | Bản đã chứng nhận trước, không bị đổi chỉ vì candidate tồn tại |

`H17`, `I17` và `M17` không bắt buộc có cùng thời điểm nghiệp vụ của mọi dòng. Chúng là các ảnh **được hợp đồng C17 chỉ rõ**. Với nguồn thực, phải giải thích cách chốt và tái lập từng ảnh; không có cơ sở thì ghi UNKNOWN. Không dùng đồng hồ của máy điều phối để tự tạo bằng chứng snapshot nguồn.

## 2. Ánh xạ bản thiết kế sang khả năng SAP thực sự hỗ trợ

### 2.1 Phần nào là tính năng sản phẩm, phần nào là quy tắc lab?

SAP cho phép nhóm các object/task đủ điều kiện vào task chain, sắp chuỗi hoặc nhánh song song. Object phải đáp ứng điều kiện triển khai và quyền của space. Khi chuẩn bị bản thiết kế, chọn **activity** của object, không chỉ tên: chạy flow khác với loại bỏ dữ liệu đã replicate/persist. Bài chỉ chọn các hoạt động tạo candidate; không chọn hoạt động xóa hoặc dọn dữ liệu. [SAP: Creating a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-task-chain-d1afbc2.md)

Bảng sau là bản ánh xạ dự kiến, chưa phải một hệ thống đã cấu hình:

| Node lab | Object/activity dự kiến | Đầu ra cần chứng minh | Giới hạn cần giữ |
|---|---|---|---|
| H | Replication flow cho đầu chứng từ | Ảnh H17 đọc lại được | Load type và source/target phải phù hợp |
| I | Replication flow cho dòng chứng từ | Ảnh I17 đọc lại được | Đếm operation không thay đối chiếu dòng |
| M | Replication flow cho danh mục | Ảnh M17 đọc lại được | Thành công kỹ thuật không chứng minh đúng version |
| F | Transformation flow | Candidate chi tiết theo RULE_SALES_3 | Target key/mapping/cách ghi được chốt riêng |
| S | Hoạt động phục vụ candidate được hỗ trợ trong thiết kế cụ thể | Tập consumer kiểm tra thực sự đọc | Không coi việc lưu định nghĩa là đã cập nhật dữ liệu |
| Q | Kiểm chứng độc lập của tổ chức | Kết quả data/context/coverage | Không là task chuẩn chỉ vì có tên trong lab |
| P | Hồ sơ đề nghị dùng C17 | Quyết định có thẩm quyền và phạm vi | Không phải thao tác công bố thật trong bài |

Với view, không giả định mọi view đều có thể persist hoặc được phép đưa vào chain; phải kiểm điều kiện của object, tham số và cơ chế bảo vệ. Nếu không có cách tạo S phù hợp, giữ S là bước mô tả cần xác minh, không tìm cách bỏ DAC để làm được task.

### 2.2 Chọn chuỗi hữu hạn cho bài toán batch

Một replication flow chạy liên tục không kết thúc giống một bước batch hữu hạn. Tài liệu SAP yêu cầu nhánh delta thích hợp dùng **Delta Load Run = At Scheduled Time** khi dùng theo lịch/task chain; cách chạy này xử lý phần delta sẵn có rồi kết thúc. Bài dùng các ảnh lab cố định, không mô phỏng cơ chế delta và không đổi run settings thật. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md)

Không suy từ đó rằng “kết thúc một lần delta” đã chứng minh bao phủ đúng cut C17. Hợp đồng còn cần bằng chứng nguồn, continuity nếu có, và đọc lại đích. Nếu chỉ thấy một flow `Active`, người thiết kế phải hỏi nó là long-running task hay một run batch còn thực hiện, không tự đổi thành Completed trong biên bản.

### 2.3 Phân biệt ba chữ gần giống nhau: ALL, ANY và Any port

- **ALL của nhánh song song:** trong bản thiết kế lab, mọi nhánh đầu vào bắt buộc đều cần thành công trước khi F đủ điều kiện.
- **ANY của nhánh song song:** có thể hữu ích khi các nhánh là phương án thay thế thật sự và sản phẩm chỉ cần một phương án đạt. H, I, M không thay thế cho nhau.
- **Any task port:** là cách nối dựa vào kết quả task trước; không phải phép gộp ba nguồn dữ liệu.

Tài liệu SAP phân biệt nhánh song song với điều kiện ANY/ALL. Đây là điều kiện tiếp tục điều phối, không phải phép kiểm đủ khóa hoặc đúng số liệu. [SAP: Run Parallel Tasks in a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/run-parallel-tasks-in-a-task-chain-363ffe9.md)

Task port mặc định Success chỉ kích hoạt bước sau khi bước trước thành công. Error nối nhánh xử lý khi thất bại, còn Any cho phép tiếp tục bất kể thành công/thất bại. Ignore Error làm thay đổi cách đánh giá lỗi của task trong chain. Vì thế, nhánh ghi nhận sự cố không được dẫn thẳng tới cổng đề nghị dùng dữ liệu. [SAP: Select Task Ports in a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-task-ports-in-a-task-chain-04dcfa7.md)

Các lựa chọn trong editor không tự quyết định yêu cầu nghiệp vụ. Tổ chức phải chỉ rõ task nào bắt buộc đối với từng sản phẩm. Không bật Ignore Error để làm màn hình xanh hoặc thay ALL bằng ANY chỉ vì một nhánh thường chậm.

## 3. Fixture C17: dữ liệu đủ để tự kiểm từng quyết định

### 3.1 Quy ước khóa và đơn vị

Toàn bộ fixture dùng hệ thống `SYN_S4`, client `100`, ledger `0L`, năm tài chính `2026`. Mã chứng từ, item và company là chuỗi; giữ số 0 đầu. Khóa item là:

`system + client + ledger + company + fiscalYear + document + item`.

H chỉ chứa đầu chứng từ. Khóa header là sáu thành phần đầu, không có item. M có khóa `system + client + company + center`. Vì ledger không có trong M của lab nên không tự thêm hoặc bỏ ở một phía join. Các khóa này là hợp đồng tổng hợp, **không** phải tuyên bố khóa chuẩn của mọi CDS SAP.

Giá trị `signedMinor` là số nguyên đơn vị nhỏ nhất: VND của fixture có scale 0, USD có scale 2. Không cộng VND và USD. Số âm đã có dấu kinh tế; không đổi dấu lần nữa khi gặp tham chiếu đảo. Zero vẫn là một dòng có danh tính.

### 3.2 Ảnh đầu chứng từ H17

| Header | Company | Document | Posting date | Status |
|---|---|---|---|---|
| H01 | V100 | 00001001 | 2026-11-30 | POSTED |
| H02 | V100 | 00001002 | 2026-11-30 | POSTED |
| H03 | V200 | 00002001 | 2026-11-30 | POSTED |

Ngày tháng trong bảng không thay mã snapshot. Một header được đọc vào tháng 12 vẫn có thể thuộc kỳ tháng 11, và một lần chạy cùng ngày có thể dùng nhầm header của ảnh khác.

### 3.3 Ảnh dòng chứng từ I17

| Nhãn | Company | Document | Item | Center | Currency | signedMinor |
|---|---|---|---|---|---|---:|
| I01 | V100 | 00001001 | 001 | C10 | VND | 1200000 |
| I02 | V100 | 00001001 | 002 | C20 | VND | -200000 |
| I03 | V100 | 00001002 | 001 | C30 | VND | 0 |
| I04 | V100 | 00001002 | 002 | C20 | VND | 300000 |
| I05 | V200 | 00002001 | 001 | C10 | USD | 12345 |
| I06 | V200 | 00002001 | 002 | C20 | USD | -345 |
| I07 | V200 | 00002001 | 003 | C30 | USD | 500 |
| I08 | V200 | 00002001 | 004 | C30 | USD | 0 |

Tự cộng trước khi xem oracle: VND có bốn dòng, USD có bốn dòng. Có hai dòng zero và hai dòng âm. I07 và I08 cùng center nhưng không được gộp nếu sản phẩm còn grain item.

### 3.4 Danh mục M17 và ảnh cũ M16

| Company | Center | Region ở M17 | Region ở M16 |
|---|---|---|---|
| V100 | C10 | NORTH | EAST |
| V100 | C20 | SOUTH | SOUTH |
| V100 | C30 | CENTRAL | CENTRAL |
| V200 | C10 | NORTH | NORTH |
| V200 | C20 | SOUTH | SOUTH |
| V200 | C30 | SOUTH | SOUTH |

Cả hai ảnh đều có sáu khóa duy nhất. Dùng M16 không tạo fan-out và không thay amount. Sai sót chỉ lộ qua contract/version và payload/vùng của I01. Không có cơ sở để gọi M16 “không khác gì” vì tổng toàn công ty không thay đổi.

### 3.5 Expected độc lập cho output F/S

Quy tắc RULE_SALES_3:

1. Giữ toàn bộ tám item của I17 trong phạm vi fixture.
2. Ghép đúng một H17 theo header key; lỗi thiếu/trùng header phải được báo, không chọn tùy ý.
3. Ghép đúng một M17 theo namespace/company/center; lỗi thiếu/trùng master phải được báo.
4. Giữ nguyên khóa, amount, currency, center và thêm `postingDate`, `region`.
5. Gắn cut C17 và rule đúng nghĩa; attempt không trở thành khóa nghiệp vụ.

| Nhãn | Posting date kỳ vọng | Region kỳ vọng | signedMinor | Currency |
|---|---|---|---:|---|
| I01 | 2026-11-30 | NORTH | 1200000 | VND |
| I02 | 2026-11-30 | SOUTH | -200000 | VND |
| I03 | 2026-11-30 | CENTRAL | 0 | VND |
| I04 | 2026-11-30 | SOUTH | 300000 | VND |
| I05 | 2026-11-30 | NORTH | 12345 | USD |
| I06 | 2026-11-30 | SOUTH | -345 | USD |
| I07 | 2026-11-30 | SOUTH | 500 | USD |
| I08 | 2026-11-30 | SOUTH | 0 | USD |

Bảng tổng hợp phục vụ tự đối chiếu:

| Grain nhóm | Số item | VND minor | USD minor |
|---|---:|---:|---:|
| V100 toàn công ty | 4 | 1300000 | Không có nhóm |
| V200 toàn công ty | 4 | Không có nhóm | 12500 |
| V100/NORTH | 1 | 1200000 | Không có nhóm |
| V100/SOUTH | 2 | 100000 | Không có nhóm |
| V100/CENTRAL | 1 | 0 | Không có nhóm |
| V200/NORTH | 1 | Không có nhóm | 12345 |
| V200/SOUTH | 3 | Không có nhóm | 155 |

“Không có nhóm” khác một nhóm có item zero. V100/CENTRAL phải tồn tại vì I03, còn V100/USD không có dòng trong fixture. Bỏ I03 không đổi tổng VND nhưng làm sai tập khóa và coverage của nhóm.

## 4. Thiết kế chain trước khi nghĩ đến lịch chạy

### 4.1 Bảng phụ thuộc là hợp đồng review

| Node | Đọc | Ghi candidate | Phụ thuộc bắt buộc | Điều kiện hoàn tất logic lab |
|---|---|---|---|---|
| H | H17 | H_STAGE_C17 | Không | Ba header đúng key/payload và snapshot |
| I | I17 | I_STAGE_C17 | Không | Tám item đúng key/payload và snapshot |
| M | M17 | M_STAGE_C17 | Không | Sáu member đúng key/payload và snapshot |
| F | Ba candidate H/I/M | F_STAGE_C17 | H, I, M | Đủ tám output theo rule; không tự mở consumer |
| S | F_STAGE_C17 | S_CANDIDATE_C17 | F | Phép đọc candidate có đúng output đã chốt |
| Q | S, expected và bằng chứng run/context | Hồ sơ kiểm chứng | S và evidence H/I/M/F | PASS chỉ khi mọi cổng đúng phạm vi đạt |
| P | Hồ sơ Q | Phiếu đề nghị dùng | Q PASS | Chỉ là quyết định lab, không đổi hệ thống |

Tác vụ H/I/M có thể song song trong thiết kế này vì không chia sẻ writer và đã có ảnh nguồn bất biến. Điều đó không có nghĩa ba replication flow thật luôn độc lập về nguồn lực. Nếu cùng nguồn SAP có budget thấp, phải cân nhắc chạy nối tiếp hoặc giới hạn mức song song bằng kế hoạch được chủ nguồn chấp thuận. Tính độc lập dữ liệu không tự bảo đảm đủ connection, CPU hay memory.

### 4.2 Bản tuần tự tối thiểu và bản song song

Bản dễ review nhất có thể là H → I → M → F → S. Nó buộc mọi nhánh hoàn tất trước F nhưng thời gian chờ có thể dài hơn. Với thời lượng **giả định** H=4, I=9, M=6, F=3, S=2 phút:

- Nối tiếp hoàn toàn: `4 + 9 + 6 + 3 + 2 = 24 phút`.
- H/I/M độc lập chạy đồng thời, không tranh tài nguyên: `max(4,9,6) + 3 + 2 = 14 phút`.
- Giảm lý thuyết: `10 phút`, không phải số đo tenant.

Chưa cộng Q, phê duyệt, thời gian queue, độ trễ metadata hoặc đọc consumer. Nếu I chỉ dài 9 phút khi chạy một mình nhưng dài 17 phút khi cạnh tranh với H/M thì con số 14 không còn đúng. Không lấy phép tính critical path này làm SLA hay cam kết tiết kiệm nguồn SAP.

### 4.3 Blueprint trên editor, chưa thực hiện thao tác thật

Trong không gian thiết kế được cho phép, người thực hiện có thể lập kế hoạch:

1. Đối chiếu object và activity thực tế với bảng phụ thuộc, owner và phiên bản đã duyệt.
2. Mở thiết kế task chain, thêm H/I/M phù hợp thành nhánh song song; xác minh ALL cho ba đầu vào bắt buộc.
3. Nối F sau điểm hội tụ bằng đường thành công, sau đó nối S nếu S là activity được hỗ trợ cho loại object.
4. Xem chi tiết từng node để kiểm technical name, space, activity và tham số có hiệu lực; không dựa riêng business name.
5. Ghi riêng nhánh chẩn đoán lỗi. Không nối đường Error/Any vào quyết định dùng candidate.
6. Xem warnings/errors và mọi object đang được chain khác sử dụng; xử lý bằng phối hợp owner, không bỏ qua.
7. Chuẩn bị bảng ánh xạ định nghĩa đã duyệt → bản triển khai → run → tập dữ liệu sẽ đọc lại. Ghi phần chưa kiểm chứng.

Tài liệu SAP mô tả các thao tác tạo chain, thêm object, chọn nhánh và task port; các bản định nghĩa/triển khai là điều kiện khác với kết quả dữ liệu. Bài dừng ở blueprint, không Save/Deploy/Run trong tenant. Các default parameter của object cũng phải được xem xét; không giả sử một tham số đặt tên “month” tự nhận cùng kỳ từ parent nếu chưa có cơ chế truyền được hỗ trợ. [SAP: Creating a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-task-chain-d1afbc2.md)

### 4.4 Khi khác space

Một nhánh được sở hữu ở space khác phải giữ đúng ranh giới quyền và owner. SAP hỗ trợ nest/share task chain trong điều kiện quyền và triển khai cụ thể; không nên suy rằng nhìn thấy một remote table được share thì có thể đưa trực tiếp nó vào chain của space nhận. Lập danh sách child chain, space nguồn, owner và quyền chạy được phê duyệt. [SAP: Nest and Share Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/nest-and-share-task-chains-8067b77.md)

Không sao chép quyền rộng từ người quản trị sang tài khoản chạy để giải quyết một object không hiện ra. Thiếu khả năng hoặc quyền là BLOCKED/UNKNOWN trong thiết kế; nó không cho phép lách sang view không được bảo vệ hay dùng tài khoản khác ngoài phương án đã duyệt.

## 5. Các ca thất bại phải thấy được trước khi đưa vào lịch

### 5.1 Nhánh I thất bại sau khi chỉ có sáu dòng

Trong attempt A1, H và M hoàn tất; I chỉ để lại sáu dòng, thiếu I04 và I06. Chưa xác định được tác động ghi thật của một lỗi nạp, nên đây chỉ là **ảnh quan sát tổng hợp** của lab. Không suy ra mọi replication flow lỗi đều để lại số dòng như vậy.

| Nhánh | Thời điểm bắt đầu | Kết thúc | Trạng thái lab | Ảnh quan sát |
|---|---:|---:|---|---|
| H | 0 | 4 | Completed | H17, ba header |
| I | 0 | 9 | Failed | I17 partial, sáu item |
| M | 0 | 6 | Completed | M17, sáu member |
| F | Chưa chạy | Chưa chạy | NotTriggered | Chưa có candidate hợp lệ |

Với ALL, F không đủ điều kiện. Với ANY đặt sai, một nhánh H thành công không thể thay dữ liệu item còn thiếu. Nếu vẫn dựng F từ sáu dòng quan sát, output VND=1000000 và USD=12845 minor. Tổng USD **cao hơn** chuẩn 345 vì dòng bị thiếu I06 là một khoản âm. Không có quy tắc “thiếu dòng thì mọi tổng đều thấp”.

### 5.2 M hoàn tất nhưng dùng M16

Một cấu hình M đọc M16 rồi ghi thành công vẫn cho sáu member. F có thể ra tám dòng và các tổng VND/USD chuẩn, nhưng I01 có region EAST thay NORTH. Có hai cổng phát hiện độc lập:

- Manifest input không khớp C17/H17/I17/**M17**.
- Payload kỳ vọng của I01 và bucket V100/NORTH không khớp.

Không sửa expected sang M16 chỉ để candidate PASS. Nếu nghiệp vụ thật quyết định dùng cấu trúc cũ, phải có hợp đồng/version sản phẩm mới và lý do; không đổi lịch sử của C17.

### 5.3 Mọi task xanh nhưng mất dòng zero

Giả sử S thiếu I03 do một bộ lọc `amount <> 0` không có trong hợp đồng. S có bảy dòng, VND1300000/USD12500 vẫn đúng. Cổng khóa giữ HOLD, và nhóm V100/CENTRAL biến mất. Thông báo “chain Completed” không sửa được sự thiếu đó.

### 5.4 Thành công cũ được tái sử dụng sau lỗi

H/M đã hoàn tất A1; I được thử lại A2 và thành công. Có thể tránh lặp lại công việc H/M nếu bằng chứng cho thấy output của chúng vẫn là ảnh H17/M17 đúng C17, chưa bị writer khác thay và còn đọc lại được. Không được dùng “task trước từng Completed” thay cho điều kiện hiện tại.

Ví dụ H17 đã bị một run C18 ghi đè vào cùng staging table sau A1. Khi thử lại I17, thứ tự chain vẫn có vẻ hợp lệ nhưng output F có thể ghép C18 với C17. Biện pháp kiểm là gắn manifest/readback/writer evidence, không phải thêm attempt vào khóa fact để che sự trộn ảnh.

## 6. Oracle trong bộ nhớ: kiểm chain và dữ liệu riêng

Đoạn mã sau tự chứa. Phần `build` mô phỏng quy tắc biến đổi từ các bảng lab; phần `expected` được nhập độc lập theo bảng ở mục 3.5, không lấy output của `build` làm chuẩn. Phần `ready` chỉ là mô hình điều kiện tiếp tục, **không** là scheduler hoặc API SAP. Các biến `Completed`, `Failed`, `Running` là nhãn lab.

`compare` kiểm tập key, multiplicity và payload; không gộp trùng. `certify` không cấp quyền hoặc công bố gì: nó chỉ trả báo cáo PASS/HOLD/UNKNOWN của fixture. Một phép kiểm không thay phép kia.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const clone = x => structuredClone(x);
const ns = {system:'SYN_S4', client:'100', ledger:'0L', fiscalYear:'2026'};
const rawHeaders = [
 ['H01','V100','00001001','2026-11-30'],
 ['H02','V100','00001002','2026-11-30'],
 ['H03','V200','00002001','2026-11-30']
];
const headers = rawHeaders.map(([id,company,document,postingDate]) =>
 ({...ns,id,company,document,postingDate,status:'POSTED'}));
const rawItems = [
 ['I01','V100','00001001','001','C10','VND',1200000],
 ['I02','V100','00001001','002','C20','VND',-200000],
 ['I03','V100','00001002','001','C30','VND',0],
 ['I04','V100','00001002','002','C20','VND',300000],
 ['I05','V200','00002001','001','C10','USD',12345],
 ['I06','V200','00002001','002','C20','USD',-345],
 ['I07','V200','00002001','003','C30','USD',500],
 ['I08','V200','00002001','004','C30','USD',0]
];
const items = rawItems.map(([id,company,document,item,center,currency,signedMinor]) =>
 ({...ns,id,company,document,item,center,currency,signedMinor}));
const rawMaster = [
 ['V100','C10','NORTH'],['V100','C20','SOUTH'],['V100','C30','CENTRAL'],
 ['V200','C10','NORTH'],['V200','C20','SOUTH'],['V200','C30','SOUTH']
];
const master = rawMaster.map(([company,center,region]) =>
 ({system:ns.system,client:ns.client,company,center,region}));
const master16 = clone(master);
master16[0].region = 'EAST';
const hFields = ['system','client','ledger','company','fiscalYear','document'];
const iFields = [...hFields,'item'];
const mFields = ['system','client','company','center'];
const key = (row, fields) => JSON.stringify(fields.map(f => row[f]));
const validStrings = (r,fields) => fields.every(f =>
 typeof r[f] === 'string' && r[f].trim() !== '');
function unique(rows,fields,label) {
 const seen = new Set();
 for (const r of rows) {
  assert(validStrings(r,fields),label+':INVALID_KEY');
  const k = key(r,fields);
  assert(!seen.has(k),label+':DUPLICATE_KEY'); seen.add(k);
 }
 return true;
}
function validateInputs(h,i,m) {
 unique(h,hFields,'HEADER'); unique(i,iFields,'ITEM'); unique(m,mFields,'MASTER');
 for (const r of h) {
  assert(r.status==='POSTED','HEADER:STATUS');
  assert(/^2026-11-\d{2}$/.test(r.postingDate),'HEADER:DATE');
 }
 for (const r of i) {
  assert(validStrings(r,['center','currency']),'ITEM:ATTRIBUTE');
  assert(['VND','USD'].includes(r.currency),'ITEM:CURRENCY');
  assert(Number.isSafeInteger(r.signedMinor),'ITEM:AMOUNT');
 }
 for (const r of m) assert(validStrings(r,['region']),'MASTER:REGION');
}
function build(h,i,m) {
 validateInputs(h,i,m);
 const hm = new Map(h.map(r => [key(r,hFields),r]));
 const mm = new Map(m.map(r => [key(r,mFields),r]));
 return i.map(r => {
  const hr = hm.get(key(r,hFields)), mr = mm.get(key(r,mFields));
  assert(hr,'ITEM:MISSING_HEADER'); assert(mr,'ITEM:MISSING_MASTER');
  return {...r, postingDate:hr.postingDate, region:mr.region,
   dataCut:'C17', rule:'RULE_SALES_3'};
 });
}
// Các hàng expected nhập độc lập; không gọi build để tạo chuẩn.
const rawExpected = [
 ['I01','V100','00001001','001','C10','VND',1200000,'NORTH'],
 ['I02','V100','00001001','002','C20','VND',-200000,'SOUTH'],
 ['I03','V100','00001002','001','C30','VND',0,'CENTRAL'],
 ['I04','V100','00001002','002','C20','VND',300000,'SOUTH'],
 ['I05','V200','00002001','001','C10','USD',12345,'NORTH'],
 ['I06','V200','00002001','002','C20','USD',-345,'SOUTH'],
 ['I07','V200','00002001','003','C30','USD',500,'SOUTH'],
 ['I08','V200','00002001','004','C30','USD',0,'SOUTH']
];
const expected = rawExpected.map(
 ([id,company,document,item,center,currency,signedMinor,region]) =>
 ({...ns,id,company,document,item,center,currency,signedMinor,region,
 postingDate:'2026-11-30',dataCut:'C17',rule:'RULE_SALES_3'}));
const payloadFields = ['center','currency','signedMinor','postingDate','region','dataCut','rule'];
const payload = r => JSON.stringify(payloadFields.map(f => r[f]));
function totals(rows) {
 const t = {VND:0,USD:0};
 for (const r of rows) {
  assert(['VND','USD'].includes(r.currency),'TOTAL:CURRENCY');
  assert(Number.isSafeInteger(r.signedMinor),'TOTAL:AMOUNT');
  t[r.currency] += r.signedMinor;
  assert(Number.isSafeInteger(t[r.currency]),'TOTAL:OVERFLOW');
 }
 return t;
}
function bagByKey(rows) {
 const map = new Map();
 for (const r of rows) {
  assert(validStrings(r,iFields),'COMPARE:INVALID_KEY');
  assert(Number.isSafeInteger(r.signedMinor),'COMPARE:AMOUNT');
  const k = key(r,iFields);
  if (!map.has(k)) map.set(k,[]);
  map.get(k).push(r);
 }
 return map;
}
function compare(actual,reference=expected) {
 unique(reference,iFields,'EXPECTED');
 const a=bagByKey(actual), e=bagByKey(reference);
 let missing=0,extra=0,copies=0,changed=0;
 for (const [k,rs] of a) {
  copies += rs.length-1;
  if (!e.has(k)) extra++;
 }
 for (const [k,rs] of e) {
  if (!a.has(k)) missing++;
  else if (a.get(k).length===1 && payload(a.get(k)[0])!==payload(rs[0])) changed++;
 }
 return {rows:actual.length,keys:a.size,missing,extra,copies,changed,
  totals:totals(actual),pass:missing===0&&extra===0&&copies===0&&changed===0};
}
const contract = {cut:'C17',header:'H17',item:'I17',master:'M17',
 rule:'RULE_SALES_3',definition:'DEF_CHAIN_7',batch:'B_C17'};
const goodEvidence = {
 context:clone(contract),
 tasks:{H:'Completed',I:'Completed',M:'Completed',F:'Completed',S:'Completed'},
 observed:{H:true,I:true,M:true,F:true,S:true},
 trace:[{task:'H',end:4,status:'Completed'},
  {task:'I',end:9,status:'Completed'},{task:'M',end:6,status:'Completed'},
  {task:'F',start:9}],
 inputsStillBound:true, writerConflict:false
};
function contextOK(actual) {
 return Object.keys(contract).every(k => actual?.[k]===contract[k]);
}
function ready(states, mode='ALL') {
 assert(['ALL','ANY'].includes(mode),'INVALID_MODE');
 const p=['H','I','M'].map(k=>states[k]==='Completed');
 return mode==='ALL' ? p.every(Boolean) : p.some(Boolean);
}
function certify(rows,evidence) {
 const data=compare(rows);
 const context=contextOK(evidence.context);
 const observed=['H','I','M','F','S'].every(k=>evidence.observed[k]===true);
 const states=['H','I','M','F','S'].every(k=>evidence.tasks[k]==='Completed');
 const stable=evidence.inputsStillBound===true && evidence.writerConflict===false;
 const order=Array.isArray(evidence.trace) && orderOK(evidence.trace);
 const decision=!observed?'UNKNOWN':data.pass&&context&&states&&stable&&order?'PASS':'HOLD';
 return {decision,data,context,observed,states,stable,order};
}
// Trace chỉ kiểm giả định ALL của lab: mọi tiền nhiệm đã hoàn tất trước F.
function orderOK(trace) {
 const f=trace.find(r=>r.task==='F');
 if (!f) return false;
 return ['H','I','M'].every(k=>{
  const p=trace.find(r=>r.task===k);
  return p && p.status==='Completed' && Number.isFinite(p.end) &&
   Number.isFinite(f.start) && p.end<=f.start;
 });
}
const full=build(headers,items,master);
assert(same(totals(full),{VND:1300000,USD:12500}),'BASE_TOTAL');
assert(compare(full).pass,'BASE_PAYLOAD');
assert(certify(full,goodEvidence).decision==='PASS','A_PASS');
const partialItems=items.filter(r=>!['I04','I06'].includes(r.id));
const partial=build(headers,partialItems,master);
const failed={H:'Completed',I:'Failed',M:'Completed'};
assert(!ready(failed,'ALL') && ready(failed,'ANY'),'B_ALL_NOT_ANY');
assert(same(totals(partial),{VND:1000000,USD:12845}),'B_PARTIAL_TOTAL');
assert(compare(partial).missing===2 && !compare(partial).pass,'B_MISSING');
const bEv=clone(goodEvidence);bEv.tasks.I='Failed';
assert(certify(partial,bEv).decision==='HOLD','B_HOLD');
const stale=build(headers,items,master16);
const cEv=clone(goodEvidence);cEv.context.master='M16';
assert(same(totals(stale),totals(full)),'C_TOTAL_EQUAL');
assert(compare(stale).changed===1,'C_WRONG_REGION');
assert(certify(stale,cEv).decision==='HOLD','C_STALE_HOLD');
const lostZero=full.filter(r=>r.id!=='I03');
assert(same(totals(lostZero),totals(full)),'D_ZERO_TOTAL_EQUAL');
assert(compare(lostZero).missing===1,'D_MISSING_ZERO');
assert(certify(lostZero,goodEvidence).decision==='HOLD','D_HOLD');
const compensated=clone(full);compensated[0].signedMinor+=100;
compensated[1].signedMinor-=100;
assert(same(totals(compensated),totals(full)),'E_TOTAL_EQUAL');
assert(compare(compensated).changed===2,'E_TWO_PAYLOADS');
assert(certify(compensated,goodEvidence).decision==='HOLD','E_HOLD');
const changedContext=clone(goodEvidence);changedContext.context.item='I18';
assert(certify(full,changedContext).decision==='HOLD','F_CONTEXT');
const unknown=clone(goodEvidence);unknown.observed.I=false;
assert(certify(full,unknown).decision==='UNKNOWN','G_UNKNOWN');
const overwritten=clone(goodEvidence);overwritten.inputsStillBound=false;
assert(certify(full,overwritten).decision==='HOLD','H_RETRY_INPUT_CHANGED');
const conflict=clone(goodEvidence);conflict.writerConflict=true;
assert(certify(full,conflict).decision==='HOLD','I_CONCURRENT_WRITER');
const duplicate=[...full,clone(full[2])];
assert(same(totals(duplicate),totals(full)),'J_DUPLICATE_ZERO_TOTAL');
assert(compare(duplicate).copies===1,'J_DUPLICATE_ZERO_COPY');
assert(certify(duplicate,goodEvidence).decision==='HOLD','J_HOLD');
const traceGood=[{task:'H',end:4,status:'Completed'},
 {task:'I',end:9,status:'Completed'},{task:'M',end:6,status:'Completed'},
 {task:'F',start:9}];
assert(orderOK(traceGood),'K_ORDER_GOOD');
const traceEarly=clone(traceGood);traceEarly[3].start=4;
assert(!orderOK(traceEarly),'K_ORDER_EARLY');
const earlyEvidence=clone(goodEvidence);earlyEvidence.trace=traceEarly;
assert(certify(full,earlyEvidence).decision==='HOLD','K_EARLY_HOLD');
assert(!ready({H:'Completed',I:'Running',M:'Completed'}),'K_RUNNING_NOT_READY');
// H/M được tái dùng chỉ khi evidence giữ nguyên; A2 không vào business key.
const retryEvidence=clone(goodEvidence);
retryEvidence.attempts={H:'A1',I:'A2',M:'A1',F:'A2',S:'A2'};
assert(certify(full,retryEvidence).decision==='PASS','L_BOUND_RETRY');
const replayOutput=build(headers,items,master);
assert(compare(replayOutput).pass && replayOutput.length===8,'L_REBUILD_SAME');
assert(compare([...full,...replayOutput]).copies===8,'L_APPEND_NOT_SAME');
function mustThrow(fn,label) {let threw=false;try{fn();}catch{threw=true;}assert(threw,label);}
mustThrow(()=>build([...headers,clone(headers[0])],items,master),'N_DUP_HEADER');
mustThrow(()=>build(headers,items,[...master,clone(master[0])]),'N_DUP_MASTER');
const badKey=clone(items);badKey[0].item=null;
mustThrow(()=>build(headers,badKey,master),'N_NULL_KEY');
const badAmount=clone(items);badAmount[0].signedMinor=null;
mustThrow(()=>build(headers,badAmount,master),'N_NULL_AMOUNT');
const badCurrency=clone(items);badCurrency[0].currency='';
mustThrow(()=>build(headers,badCurrency,master),'N_CURRENCY');
const missingHeader=headers.filter(r=>r.id!=='H02');
mustThrow(()=>build(missingHeader,items,master),'N_MISSING_HEADER');
const missingMaster=master.filter(r=>!(r.company==='V100'&&r.center==='C10'));
mustThrow(()=>build(headers,items,missingMaster),'N_MISSING_MASTER');
const badReference=[...expected,clone(expected[0])];
mustThrow(()=>compare(full,badReference),'N_DUP_EXPECTED');
assert(compare([...full].reverse()).pass,'ORDER_INVARIANT');
console.log('A PASS; B-J HOLD/UNKNOWN as specified; K ordering PASS; L retry/replay PASS');
console.log('baseline rows8 keys8; VND1300000 USD12500 minor');
console.log('partial rows6; VND1000000 USD12845 minor; missing2');
console.log('ALL_SYNTHETIC_CHAIN_ASSERTIONS_PASSED');
```

### 6.1 Những gì oracle chứng minh và chưa chứng minh

Oracle chứng minh những bất biến đã lập trình cho fixture: đủ input trước F theo mô hình ALL; dữ liệu không thiếu/thừa/lặp/sai payload; context khớp; phần bằng chứng bắt buộc có mặt; tái dùng input sau retry không bị đổi trong hồ sơ lab. Nó không chạy graph bất đồng bộ, không đo queue, không kiểm transaction, không tạo snapshot nguồn và không kiểm cơ chế retry/native log thực tế của SAP.

`observed=true` và `inputsStillBound=true` là đầu vào giả định, không phải một công cụ xác minh tenant. Trong thực tế, phải chứng minh các điều kiện đó bằng readback và bằng chứng trong phạm vi được phép. Chỉ thay boolean thành true không tạo chứng nhận. Tương tự, đoạn mã gắn `dataCut:'C17'` không chứng minh bản thân item xuất phát từ cut C17; cổng context/readback độc lập mới có nhiệm vụ phát hiện gắn nhãn sai.

`validateInputs` chỉ kiểm miền ngày hẹp của fixture bằng biểu thức chuỗi, không phải bộ kiểm lịch tổng quát. Không mang nguyên hàm này đi chấp nhận ngày bất kỳ hoặc CDS thật. Các khóa hợp lệ còn phải phù hợp metadata và phạm vi nguồn thực tế. `compare.changed` chỉ so payload trên key xuất hiện duy nhất; khi key trùng, cổng `copies` đã giữ HOLD, không diễn giải changed=0 thành payload đã đúng.

### 6.2 Ma trận kết quả dự kiến

| Ca | Dữ kiện thay đổi, độc lập với ca khác | Quan sát quan trọng | Kết luận lab |
|---|---|---|---|
| A | Đủ H17/I17/M17, evidence hợp lệ | 8 key, VND1300000/USD12500 | PASS fixture |
| B | I Failed, thiếu I04/I06 | ALL không mở F; ANY đặt sai có thể mở; 6 key | HOLD |
| C | M16 thay M17 | Count/totals đúng, I01 sai region, context sai | HOLD |
| D | Bỏ I03 zero | 7 key, totals không đổi | HOLD |
| E | I01 +100, I02 -100 | 8 key, totals không đổi, 2 payload sai | HOLD |
| F | Dữ liệu giống chuẩn nhưng evidence ghi I18 | Data pass không bù context mismatch | HOLD |
| G | Chưa quan sát được bằng chứng I | Không coi missing evidence là Completed hoặc 0 | UNKNOWN |
| H | Output H/M cũ không còn gắn đúng sau retry | Không tái dùng thành công lịch sử như chứng nhận hiện tại | HOLD |
| I | Có writer giao nhau chưa xử lý | Data mẫu đúng chưa chứng minh trạng thái ổn định | HOLD |
| J | Lặp I03 zero | 9 dòng/8 key, totals không đổi | HOLD |
| K | F bắt đầu ở phút 4 thay vì 9 | Chưa đủ tiền nhiệm; trace bị bác bỏ | Không đủ điều kiện ALL |
| L | Retry I ở A2, H/M còn đúng ảnh; dựng lại cùng C17 | Tám key đúng; append hai output lại thì lặp 8 bản | PASS giới hạn fixture |

Không cộng tác động B với C hoặc D: mỗi ca bắt đầu lại từ baseline. Ma trận không nói SAP sẽ trả các nhãn HOLD/UNKNOWN này; đây là ngôn ngữ kết luận dữ liệu của bài học.

## 7. Thử lại, dừng và chạy chồng: thiết kế để không mất ý nghĩa

### 7.1 Retry child không phải tái lập toàn bộ ảnh

SAP mô tả retry failed chain bỏ qua các task đã thành công và bắt đầu lại từ phần thất bại; run retry giữ liên kết với run gốc, trong khi child thử lại có log riêng. Vì thế phải xem cấp root và child, không chỉ ô trạng thái tổng. Việc monitor thu thập trạng thái có độ trễ cũng làm hai màn hình có thể khác nhau tại một thời điểm. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

Áp dụng vào lab, trước đề xuất retry I cần ba câu trả lời:

1. **Cùng công việc không?** Logical batch vẫn B_C17, source cut không bị đổi âm thầm sang C18.
2. **Input thành công còn dùng được không?** H/M có readback H17/M17 và không bị writer khác thay; không chỉ giữ một status cũ.
3. **Thử lại có tác động gì lên đích?** Quy tắc dựng lại/upsert/append đã được kiểm riêng, khóa đủ grain và vùng ngoài phạm vi được bảo toàn.

Hồ sơ A2 phải giữ lỗi A1 và phần nào được làm lại. Không sửa nhật ký A1 thành “mọi việc luôn thành công”. Trường hợp output H/M không còn đúng phải lập kế hoạch khôi phục input hoặc batch mới được duyệt; không dùng oracle PASS cho full fixture để giả rằng output thật vẫn còn nguyên.

### 7.2 Rerun cùng cut khác chạy ảnh mới

Với C17 bất biến, dựng lại output đúng có tám key như cũ. Append output vào chính nó có 16 dòng, tám key và tám bản sao dư; tiền thành VND2600000/USD25000 minor. Việc `attempt=A2` khác A1 không biến những dòng lặp thành tám giao dịch mới hợp lệ.

Nếu nguồn đã sang C18, phải có expected C18 và chính sách xử lý khóa mới, sửa, vắng mặt. Không so C18 với expected C17 rồi kết luận hệ thống thiếu/thừa do retry. Cũng không lấy total C17 làm chuẩn cho mọi lần chain chạy trong ngày. Manifest là một phần của câu hỏi nghiệm thu, không phải trang trí của log.

### 7.3 Không đánh đồng Cancel với rollback

Tài liệu SAP nêu tác động cancel phụ thuộc child object đã chạy. Một yêu cầu cancel không có nghĩa mọi child đã dừng ngay hoặc mọi dữ liệu đã được hoàn nguyên. Trước khi báo trạng thái, đọc cấp child và tác động đích được hỗ trợ, giữ bản consumer trước nếu chưa chứng minh candidate. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

Trong bài không mô phỏng rollback. Nếu chỉ biết “người vận hành bấm Cancel lúc phút 7”, chưa thể suy rằng I chưa ghi dòng nào hoặc F không thể còn chạy. Kết luận đúng là trạng thái child/candidate cần xác minh; P vẫn HOLD. Không viết một lệnh xóa staging để “đưa về sạch” khi chưa biết owner, các writer và cơ chế phục hồi.

### 7.4 Chạy chồng phải xét writer chứ không chỉ tên chain

Hai chain khác tên vẫn có thể cùng ghi `F_STAGE`. Một lịch của I và một lượt chạy chain chứa I cũng có thể tranh cùng object. SAP có các giới hạn run cụ thể tùy flow, nhưng giới hạn đó không chứng minh mọi xung đột nhiều writer đã được loại bỏ. Bản thiết kế phải liệt kê writer, object đích, vùng ghi, lịch còn tồn tại và owner.

Lab dùng cổng `writerConflict` như một yêu cầu bằng chứng, không triển khai lock hay lease. Nếu cổng chưa giải quyết, không công bố candidate dù một phép SELECT trong lúc kiểm cho kết quả đúng. Một ảnh đọc đúng ở một thời điểm không chứng minh sẽ không bị lượt khác ghi đè ngay sau đó.

### 7.5 ANY không hủy nghĩa vụ của nhánh còn lại

Tài liệu chạy task chain phân biệt điều kiện tiếp tục nhánh với trạng thái cuối và hành vi retry nhánh lỗi. Không nên suy “đã có một nhánh thành công nên các nhánh khác không còn quan trọng hoặc không được thử lại”. Với nhánh thay thế thật, còn phải chứng minh output được chọn là output nào và vì sao đáp ứng cùng hợp đồng. [SAP: Run a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/run-a-task-chain-684bd8b.md)

H/I/M trong C17 không phải ba nguồn thay thế. Chọn ANY ở đây là sai mô hình phụ thuộc ngay từ thiết kế. Không đợi tới lúc I lỗi mới bàn xem có thể “tạm dùng H và M” cho sản phẩm item hay không.

## 8. Sản phẩm mẫu: thiết kế chain và phiếu C17

Bối cảnh đầu-cuối là nhóm báo cáo cần SYN_SALES_C17 từ ba ảnh H17/I17/M17. Từ hợp đồng và expected ở mục 3, nhóm lập graph/bảng phụ thuộc, ghi HOLD của A1, kiểm điều kiện tái dùng input rồi lập phiếu A2; hai phiếu, ma trận A–L và phép so dữ liệu hợp thành sản phẩm mẫu, không phải lịch chạy thật.

### 8.1 Bộ bàn giao tối thiểu

Một bộ có thể review được gồm:

- Danh sách object/activity/space/owner, graph phụ thuộc và điều kiện cổng nối.
- Hợp đồng C17 với H17/I17/M17, rule và expected độc lập.
- Mapping input/output, grain, khóa và tác động ghi của F/S.
- Bảng trace root/child/attempt và bằng chứng hoàn tất đúng thời điểm.
- Kết quả data/context/coverage, danh sách ngoại lệ và trạng thái consumer hiện hành.
- Phương án retry có điều kiện; không chạy lại rộng chỉ vì thuận tay.
- Người chịu trách nhiệm xác minh nguồn, điều phối, dữ liệu và quyết định phát hành.

Đây không phải yêu cầu thu mọi log hoặc export toàn bộ dữ liệu thật. Chỉ giữ những phần cần thiết, đúng audience và chính sách lưu giữ. Phiếu tổng có thể dùng khóa/nhãn tổng hợp và vị trí bằng chứng được phép, không nhúng token hoặc thông tin người dùng.

### 8.2 Vì sao chọn thiết kế này?

| Quyết định | Lý do | Ca phản chứng trong bài |
|---|---|---|
| Ba input bắt buộc hội tụ theo ALL | Mỗi input bổ sung một phần không thể thay thế | B: H/M xanh nhưng I thiếu |
| Giữ staging/candidate tách khỏi consumer đã chứng nhận | Thành công kỹ thuật có thể tạo candidate sai dữ liệu | C/D/E vẫn có thể đi hết bước native |
| Chốt manifest/rule và kiểm từng payload | Cùng count/totals không chứng minh vùng đúng hoặc đủ zero | C/D/E/J |
| Retry chỉ tái dùng output còn gắn đúng ảnh | Successful trước đó có thể bị writer khác thay | H/I |
| Tách Q/P khỏi “tính năng tự có” | Một sơ đồ đẹp không thực thi phép so dữ liệu | G và giới hạn oracle |

Không khẳng định có cơ chế atomic promotion chuẩn chỉ vì lab đặt tên consumer là C16_CERTIFIED. Khi triển khai thật, cách giữ và đổi phiên bản phục vụ phải được kiến trúc/owner xác nhận theo capability và quyền. Bài chỉ chỉ ra bất biến cần bảo toàn và bằng chứng còn thiếu.

### 8.3 Phiếu lần đầu: giữ HOLD sau lỗi I

```text
Artifact: SYN_CHAIN_07 / DESIGN_AND_IN_MEMORY_ONLY
Product: SYN_SALES_C17
Logical batch: B_C17
Definition: DEF_CHAIN_7
Input contract: H17 + I17 + M17; rule RULE_SALES_3
Attempt: A1 (nhãn lab)

H: Completed, 3 header, H17
I: Failed, observed partial 6 item, I04/I06 absent
M: Completed, 6 member, M17
ALL condition before F: NOT MET
Candidate using partial I if incorrectly allowed: 6 keys
Observed partial totals: VND1000000 / USD12845 minor
Expected: 8 keys, VND1300000 / USD12500 minor
Decision: HOLD C17
Consumer: keep prior certified state in the conceptual design
Next evidence: cause/scope of I failure, current input snapshots,
               approved retry semantics and complete readback
SAP runtime/configuration/deployment: NOT EXECUTED
```

Ngay cả khi ứng viên partial không được tạo trong thiết kế đúng, số liệu của ứng viên sai vẫn hữu ích để người học thấy vì sao ANY là sai. Không ghi những số đó như bằng chứng đã quan sát một tenant thật.

### 8.4 Phiếu sau retry có điều kiện

Khi mô phỏng H/M còn đúng ảnh, I ở A2 đủ I17 và F/S được dựng lại cùng C17, phiếu ghi:

| Cổng | Kết quả fixture | Phạm vi kết luận |
|---|---|---|
| Phụ thuộc | H/I/M đã hoàn tất trước F theo trace | Chỉ graph/trace lab |
| Input context | H17/I17/M17, RULE_SALES_3, DEF_CHAIN_7 | Không tự xác minh metadata tenant |
| Data | 8 dòng/8 key; thiếu/thừa/lặp/sai payload 0 | Payload được định nghĩa trong oracle |
| Tiền | VND1300000/USD12500 minor | Hai currency riêng |
| Nhóm | V100/CENTRAL có I03 zero; V200/SOUTH ba item | Không dùng suppression làm mất coverage |
| Retry/replay | Rebuild không nhân bản; append bị bác bỏ | Không phải exactly-once của SAP |
| Vận hành thực | Chưa kiểm | UNKNOWN/HOLD cho phát hành thật |

Kết luận có thể là: “PASS cho mô hình C17 trong bộ nhớ; giữ lỗi A1 trong lịch sử. Chưa có bằng chứng native run, cấu hình có hiệu lực, writer và consumer trên SAP, nên chưa nghiệm thu vận hành hoặc cho phép công bố thật.”

### 8.5 Ngoại lệ làm đổi quyết định

- **Không đọc lại được H/M sau A1:** không suy chúng còn nguyên; UNKNOWN input stability, P HOLD.
- **I17 đã hết khả năng dựng lại theo cơ chế nguồn:** cần chủ nguồn xác nhận phương án baseline/cut mới; không tự tạo I17 từ các số tổng.
- **M16 được nghiệp vụ đề nghị dùng:** ghi yêu cầu thay contract; chưa đổi expected C17.
- **F đúng dữ liệu nhưng dùng sai technical object/version:** data sample không bù mismatch; HOLD context.
- **Thông báo thành công đã được gửi trước Q:** thông báo không tự cấp quyền dùng; phải giữ phát hiện và theo quy trình liên lạc được duyệt, không giả rằng lời báo trước là chứng nhận.
- **Một nhánh chỉ ghi log chẩn đoán lỗi:** có thể hoàn tất theo thiết kế xử lý lỗi, nhưng không thay hoàn tất dữ liệu của H/I/M.

### 8.6 Tiêu chí nghiệm thu cho bộ thiết kế

Các hàng sau độc lập; PASS ở một cổng không xóa HOLD ở cổng khác. Người review có thể dùng bảng cùng graph, fixture và hai phiếu để kiểm lại quyết định thay vì chỉ đọc một kết luận cuối.

| Given — Dữ kiện | When — Phép kiểm trong lab | Then — Kết luận bắt buộc |
|---|---|---|
| C17 với H17/I17/M17 và RULE_SALES_3 | Đối chiếu bảng đọc/ghi, predecessor và mapping object/activity | H/I/M đều bắt buộc; F sau ALL; S sau F; Q/P được nhận diện là cổng lab, không tự thành native task |
| A1 có I Failed và thiếu I04/I06 | Xét điều kiện trước F và so candidate sai nếu dùng partial | ALL chưa đạt; 6 key, VND1000000/USD12845 minor; C17 giữ HOLD, không lấy ANY thay đủ input |
| M hoàn tất bằng M16 trong khi hợp đồng yêu cầu M17 | So manifest và payload I01 độc lập | Dù tám key và hai tổng đúng, region EAST thay NORTH và context mismatch giữ HOLD |
| Candidate mất I03 hoặc lặp I08 zero trong hai ca riêng | So key/multiplicity trước tổng tiền | Ca mất có 7 key; ca lặp có 9 dòng/8 key; tổng không đổi không cho PASS |
| Retry I ở A2, H/M còn H17/M17 theo bằng chứng giả định, không writer xung đột | Dựng lại cùng C17 và kiểm trace, context, đủ tám payload cùng replay | PASS riêng fixture; attempt không vào business key; append lại tám output bị bác bỏ vì lặp |
| Oracle đạt nhưng chưa có native run, cấu hình hiệu lực hoặc consumer readback | Tách kết luận thiết kế/dữ liệu khỏi quyền và vận hành | Giữ PASS trong bộ nhớ và UNKNOWN/HOLD cho phát hành thật; owner bổ sung bằng chứng trước quyết định thực tế |

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Cách kiểm và sửa thiết kế |
|---|---|---|
| Vẽ F sau H nhưng quên I/M | Output đọc bảng cũ hoặc partial | Lập bảng read/write và đủ mọi predecessor trước vẽ |
| Dùng ANY vì có một nhánh hay lỗi | Phần dữ liệu bắt buộc bị biến thành tùy chọn | ALL cho input đồng thời bắt buộc; nhánh thay thế cần contract riêng |
| Nối Error/Any tới bước đề nghị dùng | Quy trình xử lý lỗi bị nhầm thành đường dữ liệu thành công | Tách hồ sơ lỗi khỏi cổng P; review mọi port |
| Dùng Completed như chứng nhận C17 | M16 hoặc lost-zero lọt qua | So context/khóa/payload độc lập |
| Chỉ đếm total amount | Thiếu khoản âm làm total cao hoặc zero mất không đổi total | Khóa hai phía, multiplicity, dấu và currency |
| Chạy H/M lại không cần xem ảnh còn hay không | Tăng tải, có thể lấy cut mới không tương thích | Chốt kế hoạch retry với bằng chứng input hiện tại |
| Dùng attempt làm key fact | Replayed C17 thành giao dịch mới | Key theo business grain; attempt ở evidence |
| Coi Cancel là rollback | Dữ liệu một phần hoặc child còn chạy bị bỏ quên | Đọc child/object semantics và target state |
| Cùng tên batch là đủ | Người viết có thể gắn nhãn C17 lên dữ liệu C18 | Manifest liên kết readback thực tế và expected |
| Thêm Q vào hình như một native task | Không có cơ chế nào thực sự chặn candidate sai | Ghi rõ gate ngoài chain hoặc cơ chế tích hợp được duyệt |
| Dọn staging để xử lý xung đột | Mất dữ liệu writer khác hoặc bằng chứng lỗi | Xác định owner/vùng ghi, không tự xóa |
| Mượn quyền admin để vượt prerequisite | Kết quả không đại diện tài khoản chạy được phép | Ghi blocker quyền/capability, nhờ owner xử lý đúng quy trình |

## Bài thực hành

Các bài độc lập. Chỉ tính từ dữ kiện đã cho hoặc sửa một bản sao mảng trong bộ nhớ. Không chạy SAP, tạo lịch, gửi email, dùng API hay thay quyền thật.

### Bài 1. Hoàn thiện bảng phụ thuộc và thời gian lý thuyết

**Đầu vào:** H=4, I=9, M=6, F=3, S=2 phút; H/I/M độc lập trong lab, F cần cả ba. Q mất thêm 3 phút và phê duyệt P chưa có thời lượng cam kết.

**Đầu ra:** Hai graph tuần tự/song song; thời gian tới S và tới hết Q trong giả định không tranh tài nguyên. Viết một câu giải thích vì sao chưa được gọi các con số đó là SLA phát hành.

### Bài 2. ANY có đủ cho input bắt buộc không?

**Đầu vào:** Attempt A1 ở mục 5.1. Một người đề xuất F bắt đầu phút 4 vì H đã Completed; F dùng sáu dòng item quan sát, còn lại không đổi.

**Đầu ra:** Điều kiện ALL/ANY; số key và tổng từng currency; danh sách item thiếu; kết luận trước F và trước P. Giải thích vì sao USD có thể cao hơn expected khi input thiếu.

### Bài 3. Mọi task xanh nhưng M16 được dùng

**Đầu vào:** `build(headers,items,master16)`; evidence C17 chỉ sai master snapshot thành M16. Tất cả trạng thái task là Completed.

**Đầu ra:** Rows/keys/totals; payload nào sai; bucket nào chuyển; hai cổng phát hiện độc lập. Không đổi expected C17.

### Bài 4. Hai lỗi total không nhìn thấy

**Đầu vào:** Hai ca riêng từ output chuẩn: Z bỏ I03; D thêm một bản I08 giống hệt. Không cộng dồn Z và D.

**Đầu ra:** Rows, distinct keys, missing/copies, totals và kết luận mỗi ca. Chỉ rõ vì sao `SELECT DISTINCT` hoặc suppression có thể che vấn đề thay vì giải quyết nó.

### Bài 5. Retry với input bị thay sau thành công

**Đầu vào:** H/M Completed ở A1. I thành công ở A2; sample output đang có tám key đúng expected, nhưng chưa có bằng chứng H_STAGE còn H17 và có một writer C18 chưa được giải quyết. Người vận hành muốn ghi “chain đã được phục hồi hoàn toàn”.

**Đầu ra:** Phiếu data/context/input stability/runtime riêng; bằng chứng phải xin đúng owner; điều kiện dùng lại H/M hoặc cần kế hoạch batch mới. Không đề xuất xóa bảng, đổi quyền hoặc chạy lại rộng như một phép thử.

### Bài 6. Giữ đúng nghĩa khi có ảnh mới và nhánh lỗi

**Đầu vào:** Sau A1 có một nhánh Error ghi nhận sự cố thành công. Sau đó nguồn chuyển C18. Một người gộp status của nhánh ghi nhận lỗi, output C18 và expected C17 rồi gọi là P PASS vì totals vẫn bằng 1300000/12500.

**Đầu ra:** Tối thiểu bốn lý do không thể ký; một tiêu chí nghiệm thu có input, phép kiểm và kết quả chấp nhận; một câu giới hạn bằng chứng SAP runtime. Không khẳng định C18 sai chỉ vì khác C17.

<details>
<summary>Gợi ý tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** Chuỗi H→I→M→F→S mất 24 phút tới S, 27 tới hết Q. Nhánh H/I/M song song với ALL→F→S mất 14 tới S, 17 tới hết Q. Không biết queue/tranh tài nguyên, bằng chứng source cut và thời gian P nên chưa có SLA phát hành; tất cả chỉ là giả định thời lượng của lab.

**Bài 2.** ALL=false, ANY=true với H Completed/I Failed/M Completed, nhưng ANY không đúng hợp đồng. Sáu key, thiếu I04/I06, VND1000000/USD12845 minor; USD cao hơn chuẩn 345 vì thiếu -345. F chưa đủ điều kiện; P HOLD. Một nhánh thành công không thay phần dữ liệu của nhánh khác.

**Bài 3.** Tám dòng/tám key, VND1300000/USD12500 vẫn khớp. I01 sai region EAST thay NORTH. V100/NORTH mất 1200000, V100/EAST có 1200000 thừa theo expected C17. Context master M16 khác M17 và so payload độc lập đều bắt lỗi. Không coi một total đúng là cho phép dùng version cũ.

**Bài 4.** Z có 7 dòng/7 key, missing 1, copies 0; totals không đổi. D có 9 dòng/8 key, missing 0, copies 1; totals cũng không đổi vì bản sao zero. Cả hai HOLD. DISTINCT có thể xóa bản sao D nhưng không chứng minh vì sao nó xuất hiện và không phục hồi I03 của Z; suppression chỉ thay cách hiển thị, không thay yêu cầu giữ đủ item.

**Bài 5.** Data sample có thể PASS theo tám payload đang so, nhưng input stability/writer giữ HOLD hoặc UNKNOWN; runtime chưa đủ bằng chứng. Cần manifest/readback H17/M17 cùng object version, native child/run liên quan, phạm vi writer C18 và trạng thái target được owner xác nhận. Chỉ tái dùng H/M khi chứng minh còn đúng ảnh và chưa bị thay; nếu không, lập phương án khôi phục/cut mới được duyệt. Không nâng P từ một sample đúng.

**Bài 6.** Nhánh Error thành công là bằng chứng xử lý sự cố, không phải I đã đủ; C18 khác contract C17; expected không cùng ảnh; total không kiểm khóa/payload; chưa nối đúng root/child/version/audience; chưa có bằng chứng runtime và quyền quyết định P. Tiêu chí mẫu: với manifest C17, H17/I17/M17 còn đọc lại được và writer không xung đột, khi F/S theo RULE_SALES_3 được đối chiếu đủ tám key/payload, totals riêng currency và mọi bằng chứng bắt buộc đạt, mới PASS phạm vi fixture C17 và trình gate thực tế. Kết quả trong bộ nhớ không chứng minh đã chạy hay phục hồi task chain SAP. C18 cần expected/hồ sơ riêng, không bị gọi là sai chỉ vì không thuộc C17.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở gợi ý; không cần chạy oracle hoặc truy cập tenant.

1. ANY ở nhánh song song và Any task port khác nhau ở đối tượng được đánh giá nào? Vì sao không được dùng một thuật ngữ thay thuật ngữ kia trong bản review?
2. Vì sao posting date, data cut và root run ID không thể thay thế nhau dù cả ba cùng xuất hiện trong một phiếu C17?
3. Một replication flow delta liên tục đang Active có đủ điều kiện làm một bước batch hữu hạn đã hoàn tất không? Cần xác minh gì trước khi chọn đường điều phối?
4. Vì sao Cancel hoàn tất không chứng minh candidate đã rollback hoặc consumer đã quay về ảnh trước?
5. Tám key đúng và tổng hai currency đúng đã đủ xác nhận vùng tổ chức đúng chưa? Nêu phép kiểm còn thiếu mà không dùng count lần nữa.
6. Một child chain có quyền chạy ở space nguồn có làm mọi remote table được share hiện thành object chọn được ở space nhận không? Cần giữ ranh giới thiết kế nào?
7. Khi mọi boolean evidence của oracle là true, điều gì vẫn chưa được chứng minh về runtime, snapshot và quyết định phát hành?

<details>
<summary>Gợi ý cho bảy câu tự kiểm tra</summary>

**Câu 1.** ANY của nhánh đánh giá sự thành công của các task song song để tiếp tục phần còn lại; Any port nối một task tới task kế tiếp bất kể thành công/thất bại. Chúng không phải phép kiểm tính đủ dữ liệu, và nhánh chẩn đoán lỗi không được biến thành đường duyệt candidate.

**Câu 2.** Posting date chọn kỳ nghiệp vụ của dòng; data cut xác định ảnh dữ liệu cần đối chiếu; root run ID định danh một lần điều phối và liên kết child. Nhiều run có thể xử lý cùng C17, hoặc một object được ghi bởi run khác chứa cut mới, nên phải nối bằng chứng thay vì suy từ một nhãn.

**Câu 3.** Không. Active chưa thể hiện kết thúc hữu hạn hay bao phủ cut mong đợi. Cần đối chiếu loại flow/load type, điều kiện Delta Load Run được hỗ trợ khi dùng chain, activity, bản triển khai và evidence/readback; bài không tự đổi setting hoặc chạy thử.

**Câu 4.** Cancel xử lý kích hoạt và trạng thái child theo loại object; một child đã ghi dữ liệu không tự bị đảo tác động chỉ vì hoạt động hủy hoàn tất. Phải xác minh từng child, target và phiên bản consumer trong phạm vi quyền; oracle không mô phỏng rollback.

**Câu 5.** Chưa đủ. Cần so region/postingDate/center/cut/rule theo từng full key với expected độc lập, rồi so bucket company–region–currency. M16 làm I01 sang EAST dù tám key và hai tổng không đổi.

**Câu 6.** Không. Shared/nested chain và remote table được share là hai loại đối tượng có điều kiện riêng. Kiểm object có thể chọn, space/owner, deployment và quyền chạy trên đúng đường được duyệt; không sao chép quyền admin hoặc bỏ DAC để làm object xuất hiện.

**Câu 7.** Các boolean là giả định kiểm thử, không thu thập hay xác thực bằng chứng tenant. Chúng chưa chứng minh nguồn thật tạo được snapshot, input không bị ghi đè, native task đã chạy, transaction/retry đúng hay người có thẩm quyền đã duyệt phát hành. Chỉ PASS logic của fixture theo giả định đã nêu.

</details>

## Checklist nghiệm thu

- [ ] Sản phẩm và hợp đồng C17 xác định rõ H17/I17/M17, RULE_SALES_3, grain và expected độc lập; không coi cùng tên object là cùng ảnh.
- [ ] Mỗi node có read/write, activity, space và owner; Q/P được ghi là cổng lab hoặc cơ chế kiểm riêng chưa xác minh, không tự thành task chuẩn SAP.
- [ ] H/I/M đều là input bắt buộc của F; ALL ở nhánh hội tụ không bị nhầm với Any port hoặc việc bỏ qua lỗi.
- [ ] Chỉ song song hóa nhánh độc lập sau khi xét writer và budget; 24/14 phút là mô hình không queue, không được ghi thành SLA.
- [ ] Object/capability/triển khai/quyền và loại run hữu hạn được kiểm riêng; không thay setting hoặc dùng tài khoản khác để vượt prerequisite.
- [ ] Chuỗi root/child/attempt, định nghĩa có hiệu lực và dữ liệu đọc lại được liên kết; thời điểm F không sớm hơn tiền nhiệm bắt buộc.
- [ ] Ba header, tám item, sáu master và đủ namespace/chuỗi số 0 đầu có kiểm key/null/trùng/missing partner theo hợp đồng.
- [ ] Candidate so hai phía key/multiplicity/payload, giữ I03/I08 bằng 0 và các dòng âm; không dựa riêng count hoặc nhãn xanh.
- [ ] Tổng VND1300000/USD12500 minor và các bucket riêng khớp expected; M16, lost-zero và hai payload bù tổng vẫn giữ HOLD.
- [ ] Retry chỉ tái dùng output H/M còn đúng ảnh và chưa bị writer thay; lỗi A1 không bị xóa, attempt không hợp thức hóa append replay.
- [ ] Cancel không được ghi như rollback; child đang chạy, trạng thái target, writer giao nhau và consumer trước được xác minh trước quyết định.
- [ ] Hồ sơ tách PASS fixture khỏi UNKNOWN/HOLD runtime và phê duyệt; bằng chứng đúng audience, không có secret, dữ liệu thật, lịch chạy hay triển khai được thực hiện trong bài.

## Ghi nhớ trước khi giao bản thiết kế

Task chain làm rõ **khi nào một công việc có thể được kích hoạt**. Hợp đồng dữ liệu làm rõ **đầu ra nào được coi là đúng**. Quy trình phát hành làm rõ **ai có quyền cho người khác dùng đầu ra đó**. Cả ba phải liên kết nhưng không thay thế nhau.

Một thiết kế tốt chỉ song song hóa phần thực sự độc lập, giữ mọi input bắt buộc trước biến đổi, lưu bằng chứng lỗi/thử lại và không biến nhãn xanh thành chữ ký dữ liệu. Khi chưa chứng minh được cut, phiên bản, writer, quyền hoặc readback, giữ kết luận có giới hạn thay vì tự điền một success giả.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức, mở và đối chiếu ngày **17/12/2026**. Khi áp dụng cần kiểm lại release, loại space, object/activity, run settings và quyền thực tế. Tên lab, schema, thời lượng, manifest, gate Q/P, oracle và ngưỡng quyết định là thiết kế học tập; không phải một API, scheduler hoặc bảo đảm exactly-once của SAP.

1. [Creating a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-task-chain-d1afbc2.md): điều kiện object/quyền, cấu trúc và editor task chain.
2. [Run Parallel Tasks in a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/run-parallel-tasks-in-a-task-chain-363ffe9.md): nhánh song song và điều kiện ANY/ALL.
3. [Select Task Ports in a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-task-ports-in-a-task-chain-04dcfa7.md): Success, Error, Any và Ignore Error.
4. [Run a Task Chain](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/run-a-task-chain-684bd8b.md): điều kiện chạy, tiếp tục nhánh và giới hạn diễn giải trạng thái.
5. [Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md): root/child logs, retry và tác động cancel theo object.
6. [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): nhánh delta At Scheduled Time để dùng trong task chain; không thay chứng minh data cut.
7. [Nest and Share Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/nest-and-share-task-chains-8067b77.md): nested/shared chain và ranh giới quyền giữa space.
