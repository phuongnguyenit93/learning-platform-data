# Chốt mốc nạp đầu và điểm bắt đầu nhận thay đổi

> **Trọng tâm bài học:** chốt ranh giới giữa tập dữ liệu nạp đầu và luồng thay đổi để không bỏ sót, cộng lặp hoặc công bố một báo cáo trộn nhiều trạng thái. **Nguyên tắc cốt lõi:** mốc nguồn và điểm đã áp dụng bền vững tại đích quan trọng hơn giờ bấm Run; tổng tiền khớp chỉ là một phần bằng chứng, không thay thế tập khóa và trạng thái từng dòng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mốc nhất quán của nạp đầu, vị trí nhận thay đổi, vị trí áp dụng tại đích và thời điểm công bố.
2. Viết hợp đồng chuyển tiếp initial–delta theo đúng nguồn, giao diện, consumer và chế độ được hỗ trợ.
3. Tính trạng thái đích qua các thay đổi xảy ra trong khi nạp đầu, gồm update, insert, delete và dòng đảo âm.
4. Thiết kế bằng chứng phát hiện đoạn bị hở, sự kiện bị lặp, timestamp trùng và tổng không đổi nhưng dữ liệu sai.
5. Lập quyết định tiếp tục, giữ bản cũ hoặc nạp khởi tạo lại khi không còn chứng minh được tính liên tục.

## 1. Vì sao “initial xong lúc 09:00, delta chạy từ 09:00” chưa đủ?

Một nhóm cần tạo báo cáo từ chứng từ SAP qua một bảng thu nhận trong SAP Datasphere. Lần nạp đầu kéo dài sáu phút. Trong sáu phút đó, người dùng nguồn vẫn ghi thêm chứng từ, một bản ghi dữ liệu thử được xóa và một thuộc tính phân tích thay đổi.

Nếu nhóm dùng giờ job hoàn thành làm điểm bắt đầu delta, các thay đổi đã xảy ra trong lúc initial có thể không thuộc tập ban đầu nhưng cũng không nằm trong luồng bắt đầu muộn. Nếu nhóm đọc lại mọi thay đổi rồi cộng số tiền nhận được vào tổng initial, các bản ảnh cập nhật có thể bị tính như giao dịch mới. Hai lỗi này độc lập với việc connection đã báo thành công.

Để bàn giao, cần trả lời bằng chứng cứ:

- Tập initial đại diện cho trạng thái nào của nguồn?
- Những thay đổi nào có thể phát sinh trong lúc đọc initial?
- Cơ chế được hỗ trợ giữ chúng ở đâu, từ vị trí nào và cho consumer nào?
- Đích phân biệt một bản ảnh mới của cùng khóa với một dòng nghiệp vụ mới ra sao?
- Khi lỗi xảy ra, checkpoint nào chứng minh dữ liệu đã được ghi bền vững?
- Khi nào có thể công bố báo cáo, và báo cáo được phép nói mình đầy đủ tới đâu?

Bài này chốt **hợp đồng ranh giới và bằng chứng nghiệm thu**. Nó không hướng dẫn sửa trực tiếp queue, sửa cursor nội bộ, mở lại kỳ kế toán hay can thiệp bút toán thật. Mã khóa, vị trí, timestamp và bộ dữ liệu dưới đây là tình huống học tập tự thiết kế; không phải payload hay tên trường chuẩn áp dụng cho mọi SAP extractor.

### 1.1. Ranh giới cần bảo toàn là ngữ nghĩa, không phải một con số thời gian

Giả sử báo cáo cần trạng thái hiện tại của các dòng phát sinh có dấu. Một dòng có cùng khóa nhưng số tiền được cập nhật phải thay trạng thái cũ theo hợp đồng. Một dòng điều chỉnh âm có khóa riêng vẫn là dòng hợp lệ. Một thông báo xóa vật lý của đối tượng thử nghiệm khác với cả hai trường hợp ấy.

Ngược lại, một báo cáo lịch sử phiên bản có thể cần giữ mọi phiên thay đổi. Khi đó bảng lưu sự kiện và bảng trạng thái hiện tại là hai sản phẩm khác nhau. Không đánh giá đúng sai của việc có nhiều phiên cùng khóa khi chưa xác định bảng đích dùng làm gì.

**Phạm vi của ví dụ chính:** một bảng hiện trạng phục vụ báo cáo, kèm bằng chứng kỹ thuật đủ truy vết lần nhận và áp dụng thay đổi. Tổng không bao gồm phép cộng tất cả phiên lịch sử.

## 2. Đặt tên riêng cho từng mốc

Không dùng chung nhãn `LastUpdated` cho thời gian ghi nguồn, lúc nhận dữ liệu và thời gian công bố. Một nhãn như vậy không đủ để xác định dữ liệu bị mất ở khâu nào.

| Mốc hoặc thuộc tính | Ý nghĩa phải chốt | Không được suy ra chỉ từ thuộc tính này |
|---|---|---|
| Ngày nghiệp vụ | Kỳ/ngày mà dòng tham gia chỉ tiêu | Khi dòng đã có trong đường thu nhận |
| Thời điểm thay đổi nguồn | Thời gian nghiệp vụ hoặc kỹ thuật do nguồn cung cấp | Thứ tự commit chắc chắn và toàn bộ thay đổi nếu độ chính xác có hạn |
| Mốc nhất quán initial, ký hiệu B0 | Ranh giới mà tập initial được chứng minh đại diện | Giờ client bắt đầu hoặc kết thúc tải |
| Điểm bắt đầu ghi nhận thay đổi | Vị trí/cơ chế mà thay đổi được bảo toàn cho luồng | B0 nếu hai hoạt động khởi tạo độc lập không có bảo đảm chuyển tiếp |
| Vị trí đã nhận | Đã chuyển đến một tầng của pipeline | Đã ghi vào bảng phục vụ và commit thành công |
| Vị trí đã áp dụng bền vững | Trạng thái đích đã được cập nhật, với phạm vi xác nhận rõ | Tất cả đối tượng khác cũng đã bắt kịp |
| Mốc chốt kiểm chứng B1 | Ranh giới nguồn dùng lập kết quả mong đợi | Job sẽ không còn nhận gì sau đó |
| Thời điểm công bố | Lúc phiên báo cáo được mở cho người dùng | Dữ liệu nguồn đầy đủ đến đúng thời điểm công bố |

### 2.1. Vị trí nguồn không mặc định là timestamp

Một tuyến có thể cung cấp token, request, package, sequence hoặc cơ chế quản lý trạng thái mà công cụ không công khai thành một cursor có thể sửa. Hãy dùng đúng định danh mà sản phẩm hỗ trợ cho việc đối chiếu và phục hồi. Trong bài, số `100`, `101`… chỉ là **vị trí logic giả lập đã có thứ tự**.

Không lấy số lớn nhất của cột thời gian rồi tuyên bố đó là vị trí đã áp dụng. Hai thay đổi có thể cùng timestamp hiển thị; một thay đổi có thể tới muộn; thứ tự nhận có thể khác thứ tự được phép áp dụng. Timestamp do ứng dụng ghi còn có thể khác thời điểm commit ở cơ sở dữ liệu.

Nếu chỉ có một trường ngày thay đổi và không có hợp đồng tie-breaker, xóa và độ trễ, chưa đủ căn cứ để tự tạo một CDC đáng tin cậy. Có thể cần một tuyến được hỗ trợ khác hoặc một cơ chế full snapshot có kiểm soát, thay vì hứa delta liên tục từ một bộ lọc ngày.

### 2.2. Ký hiệu dùng trong bài

```text
S(B0)          = tập hiện trạng nguồn nhất quán tại B0
C(B0, B1]      = chuỗi thay đổi sau B0, tới và gồm B1 theo hợp đồng mẫu
Apply(S, C)    = áp dụng thay đổi theo khóa và ngữ nghĩa đã chốt
T(B1)          = Apply(S(B0), C(B0, B1])

Mục tiêu nghiệm thu:
T(B1) = S(B1) trong cùng phạm vi, cùng field và cùng chính sách quyền
```

Dấu ngoặc `(B0, B1]` ở đây quy định **mô hình học tập**, không phải cú pháp để nhập vào mọi connector. Một sản phẩm có thể quản lý khoảng giao nhau, request xác nhận hoặc bản ảnh với quy tắc khác nhưng vẫn cho trạng thái cuối đúng. Hồ sơ triển khai phải mô tả cách nó đạt điều kiện tương đương, không ép token thật thành số nguyên của ví dụ.

### 2.3. Đầy đủ tại B1 khác với “không còn thay đổi nữa”

Một flow dài hạn vẫn có thể tiếp tục nhận dữ liệu sau khi phiên B1 được kiểm chứng. Báo cáo phải nói rõ nó đang thể hiện phiên nào hoặc mốc nào. Nếu phiên cũ cần tái lập, cần giữ snapshot/lịch sử đủ tái tạo và manifest; chỉ giữ một nhãn `PublishedAt` không khôi phục được các giá trị đã bị cập nhật.

Với nhiều object, đạt B1 riêng cho bảng chứng từ không tự chứng minh bảng text, master và tỷ giá đều cùng một trạng thái toàn cục. Phải chốt yêu cầu nhất quán của từng thành phần và nêu hạn chế nếu nguồn không cung cấp một ranh giới chung.

## 3. Chọn cơ chế chuyển tiếp được hỗ trợ trước khi chọn giờ chạy

### 3.1. Không tự ghép hai job độc lập thành một bảo đảm initial–delta

Tài liệu run settings của SAP Datasphere phân biệt **Initial Only**, **Initial and Delta** và **Delta Only**. Tài liệu đồng thời cảnh báo rằng bỏ initial có thể khiến nguồn và đích không nhất quán, trong đó có khoảng hở khi ghép lần nạp đầu với một tác vụ delta-only bắt đầu sau. Vì vậy, tên hai job không phải bằng chứng về một chuyển tiếp không mất dữ liệu. [SAP Help: Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

Quyết định thực hành:

1. Xác định edition/release của nguồn, loại đối tượng và giao diện đọc.
2. Xác định connection, consumer, loại space/đích và load mode thực sự hỗ trợ.
3. Ưu tiên quy trình initial–delta được sản phẩm quản lý cho tuyến đã chọn.
4. Lập bằng chứng chuyển tiếp và ca thay đổi trong lúc initial.
5. Nếu muốn tái sử dụng một baseline có sẵn, yêu cầu cơ chế handoff được tài liệu hóa và kiểm chứng; không tự nối hai mốc giờ rồi ký.

Ma trận SAP yêu cầu cả nguồn và đích hỗ trợ load type. Không suy từ việc giao diện hiển thị một lựa chọn trên connection khác rằng lựa chọn ấy hợp lệ cho source object đang dùng. [SAP Help: Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html).

### 3.2. ODP cần đúng subscription, không chỉ đúng tên DataSource

ODP có provider và consumer/subscriber. Hồ sơ ranh giới cần định danh đúng đối tượng nguồn, context và subscription liên quan tới lần khởi tạo. Không dùng một request của subscriber khác để khẳng định luồng mình đã đọc đủ. [SAP Help: Extracting and Replicating Data with Operational Data Provisioning Framework](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/202710d1cee84333a4f4d593324bdf51.html).

Ví dụ đường SAPI on-premise tới Datasphere có hướng dẫn riêng về nguồn được phát hành, điều kiện hệ thống, initial/delta và cách theo dõi. Cách extractor đưa delta vào ODQ có thể khác nhau. Không chuyển nguyên giả định của tuyến SAPI sang CDS CDC, SQL service hoặc API khác. [SAP Help: Replication Flow for ODP SAPI Datasources from On-Premise to SAP Datasphere](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518621673.html).

**Không được làm:** gọi một giao diện không thuộc phạm vi hỗ trợ chỉ để lấy token nội bộ, tạo một subscriber không được duyệt, hay sửa queue để giả lập lần bàn giao. Chọn tuyến tích hợp hợp lệ và nhờ vai trò vận hành được phép cung cấp bằng chứng cần thiết.

### 3.3. Bảng quyết định cho yêu cầu ranh giới

| Điều kiện thực tế | Quyết định có thể bảo vệ | Điều kiện còn phải chứng minh |
|---|---|---|
| Tuyến hỗ trợ initial và cập nhật trong một quy trình quản lý | Thiết kế theo quy trình đó | Thay đổi trong lúc initial được bảo toàn và áp dụng đúng |
| Chỉ hỗ trợ full snapshot hữu hạn | Thiết kế phiên snapshot và thay phạm vi có kiểm soát | Snapshot đủ/nhất quán, công bố nguyên phiên, độ mới đáp ứng |
| Chỉ cần sự kiện phát sinh sau khi đăng ký, không cần trạng thái tồn tại trước | Có thể đánh giá delta-only nếu tuyến hỗ trợ | Người dùng hiểu đây không phải toàn bộ hiện trạng/historical baseline |
| Có baseline xuất trước và muốn nối một consumer delta mới | HOLD quyết định tái sử dụng | Có handoff được hỗ trợ, đúng phạm vi và không hở giữa hai phần |
| Không còn log/request cần để tiếp tục checkpoint cũ | Không chứng nhận tiếp nối | Phương án khởi tạo lại/khôi phục được duyệt, có đối chiếu và công bố lại |
| Nguồn không bảo đảm snapshot chung cho nhiều object | Tách giới hạn nhất quán trong contract | Chính sách chấp nhận độ lệch master/text và ca kiểm chứng liên quan |

Các quyết định trên là thiết kế kiểm soát của bài, không phải menu tác vụ có cùng tên trên tất cả sản phẩm SAP.

### 3.4. Sơ đồ ranh giới và cổng công bố

```mermaid
flowchart TD
    A["Chốt contract, phạm vi và tuyến được hỗ trợ"] --> B["Xác nhận cơ chế baseline và phần thay đổi tiếp nối"]
    B --> C["Đọc đủ snapshot S0 tại B0"]
    B --> D["Bảo toàn thay đổi sau B0 của đúng consumer"]
    D --> E["Ghi nhận vị trí received"]
    C --> F["Áp dụng theo khóa, thứ tự và semantics"]
    E --> F
    F --> G["Xác nhận durable applied tại đích"]
    G --> H{"Đủ tới B1 và không cắt giao dịch?"}
    H -->|Có| I["Đối chiếu khóa, amount, thuộc tính và quyền với S1"]
    H -->|Chưa| J["Chặn công bố ứng viên, giữ phiên trước theo chính sách"]
    I -->|Đạt| K["Công bố PUB1 kèm B1 và giới hạn"]
    I -->|Sai lệch| J
    J --> L{"Còn bằng chứng liên tục để phục hồi?"}
    L -->|Có| F
    L -->|Không| M["Lập baseline và handoff mới theo quy trình được duyệt"]
    M --> B
```

Hai nhánh từ B biểu diễn việc phải giữ cả tập ban đầu lẫn phần thay đổi, không quy định một thứ tự gọi API chung. Received chỉ là một bằng chứng trung gian; đường tới K bắt buộc đi qua durable applied và đối chiếu dữ liệu. Nhánh M không cho phép sửa cursor hoặc xóa bảng đang phục vụ để làm qua kiểm tra.

## 4. Ví dụ hoàn chỉnh: initial đang chạy nhưng nguồn vẫn thay đổi

### 4.1. Hợp đồng INIT-HANDOFF-V1

Nhóm học tập muốn đối chiếu hiện trạng các dòng phát sinh EUR của tháng 01/2027. Đây là tập thử, không có thao tác sửa hoặc xóa bút toán SAP đã hạch toán. Các sự kiện update/delete mô phỏng khả năng của một đối tượng dữ liệu thử nghiệm; dùng nguồn thực phải xác minh loại thay đổi nào hợp lệ và được phát ra.

```text
Contract: INIT-HANDOFF-V1
SourceDataset: EDU_DOCUMENT_LINES
Baseline: S0, B0 = 100
ValidationBoundary: B1 = 109
BusinessScope: PostingDate từ 2027-01-01 tới trước 2027-02-01
CompanyScope: 1000 và 2000 cho danh tính kiểm thử U_ALL
Measure: SignedAmountEUR, số tiền có dấu đã thống nhất vai trò
Currency: EUR cho toàn bộ dòng mẫu; không có chuyển đổi tiền
TargetMeaning: một hiện trạng mới nhất cho mỗi khóa nghiệp vụ
BusinessKey: SourceSystem + CompanyCode + FiscalYear + Document + Item
InitialConsistency: toàn bộ S0 đại diện cho B0 theo giả định bộ thử
ChangeSemantics: U thay bản ảnh cùng khóa; I thêm khóa; D bỏ đúng khóa
Publication: chỉ sau khi initial đầy đủ và áp dụng liên tục đến B1
```

Tất cả dòng có `SourceSystem=EDU1`, `FiscalYear=2027`, `Item=001`. Cột `Rxx` là nhãn ngắn cho khóa đầy đủ, không thay thế khóa đó trong mapping. Tên chứng từ `900001`…`900013` là mã học tập; giá trị không nói đây là một SAP DataSource chuẩn.

Quyền thử: U_ALL xem cả hai công ty; U_1000 chỉ xem công ty 1000. Các bảng nguồn trong bài dành cho người kiểm thử được phép xem toàn fixture. Không gửi dữ liệu công ty 2000 cho U_1000 để “giúp đối chiếu”.

### 4.2. Snapshot S0 nhất quán tại B0=100

| Nhãn | CompanyCode | Document | PostingDate | SignedAmountEUR | AnalysisGroup | Vai trò trong kiểm thử |
|---|---|---|---|---:|---|---|
| R01 | 1000 | 900001 | 2027-01-10 | 120 | A | Dòng gốc sẽ có dòng đảo riêng |
| R02 | 1000 | 900002 | 2027-01-11 | 80 | A | Sẽ cập nhật amount của cùng khóa thử |
| R03 | 1000 | 900003 | 2027-01-12 | -20 | A | Số âm cũng có thể thay đổi |
| R04 | 1000 | 900004 | 2027-01-13 | 50 | A | Sẽ bị xóa vật lý trong bộ thử |
| R05 | 1000 | 900005 | 2027-01-14 | 30 | A | Nửa dương của cặp không được bỏ |
| R06 | 1000 | 900006 | 2027-01-14 | -30 | A | Nửa âm của cặp triệt tiêu |
| R07 | 1000 | 900007 | 2027-01-15 | 0 | A | Dòng 0 hợp lệ, không phải null |
| R08 | 2000 | 900008 | 2027-01-16 | 200 | B | Thuộc tính nhóm đổi nhưng tiền giữ nguyên |

Số kiểm soát S0:

```text
Dòng vật lý = khóa phân biệt = 8
Dương: 480 EUR, 5 dòng
Âm:    -50 EUR, 2 dòng
Zero:    0 EUR, 1 dòng
Net:   430 EUR
Công ty 1000: 230 EUR, 7 khóa
Công ty 2000: 200 EUR, 1 khóa
Nhóm A: 230; nhóm B: 200; nhóm C: 0 EUR
```

`SUM` bỏ qua null trên nhiều đường xử lý không làm null trở thành số 0 hợp lệ. Nếu amount của một dòng bắt buộc bị thiếu, phải có kiểm soát null/error và tính đầy đủ riêng; không dùng net còn cộng được làm tổng chính thức.

### 4.3. Các mốc vận hành của bộ thử

Mọi timestamp ở phần này là UTC, ngày 01/02/2027. Vị trí nguồn là giả lập để giải thích thứ tự, không yêu cầu người học sửa vị trí đó trên SAP.

| Mốc quan sát | Thời điểm | Ý nghĩa |
|---|---|---|
| Cơ chế initial–change được khởi tạo theo contract mẫu | 02:00:00Z | Có bằng chứng baseline tại B0 và bảo toàn phần sau B0 |
| Đọc dữ liệu initial S0 | 02:00:01Z–02:06:00Z | Dù kéo dài, bộ thử quy định mọi dòng initial thuộc B0 |
| Đọc/đệm các thay đổi sau B0 | Trong và sau khoảng initial | Không suy ra rằng chúng đã có trong bảng phục vụ |
| Chốt oracle ở B1=109 | Sau commit E09 | S(B1) dùng lập kết quả mong đợi |
| Áp dụng bền vững đến B1 | 02:08:00Z | Chỉ hợp lệ khi có xác nhận và kiểm chứng đúng phạm vi |
| Công bố phiên PUB1 | 02:09:00Z | Không tuyên bố dữ liệu nguồn đầy đủ đến 02:09 chỉ vì công bố lúc đó |

Nếu sản phẩm không cung cấp snapshot theo đúng cách diễn đạt B0 của bộ thử, phải chỉ ra cơ chế hỗ trợ tương đương hoặc điều chỉnh hợp đồng. Không gắn nhãn B0 cho một export đọc dữ liệu sống qua nhiều trang rồi tự cho rằng đã nhất quán.

### 4.4. Thay đổi xảy ra trong và sau khi initial đang đọc

`SourceCommitAt` dưới đây là thời điểm mô phỏng. E01 và E02 cố ý cùng giá trị thời gian hiển thị nhưng có thứ tự/vị trí khác nhau. E06/E07 cùng một giao dịch logic TX_PAIR; cổng công bố của bộ thử không được cắt giữa hai sự kiện này.

| Event | Position | SourceCommitAt | Thao tác logic | Trạng thái mới hoặc nội dung xóa | Tác động net EUR |
|---|---:|---|---|---|---:|
| E01 | 101 | 02:00:04.100Z | U R02 | Cùng khóa, 80 thành 95, nhóm A | +15 |
| E02 | 102 | 02:00:04.100Z | I R09 | 1000/900009, PostingDate 2027-01-20, +40, A | +40 |
| E03 | 103 | 02:01:10Z | D R04 | Xóa đúng khóa R04 trong tập thử; không có amount mới để SUM | -50 |
| E04 | 104 | 02:02:20Z | I R10 | 1000/900010, 2027-01-21, -120, A, tham chiếu R01 | -120 |
| E05 | 105 | 02:03:00Z | U R08 | Amount vẫn 200; nhóm B thành C | 0 |
| E06 | 106 | 02:04:00Z | I R11, TX_PAIR | 1000/900011, 2027-01-22, +25, A | +25 |
| E07 | 107 | 02:04:00Z | I R12, TX_PAIR | 1000/900012, 2027-01-22, -25, A | -25 |
| E08 | 108 | 02:05:40Z | U R03 | -20 thành -15; cùng khóa và nhóm A | +5 |
| E09 | 109 | 02:07:00Z | I R13 | 1000/900013, PostingDate 2027-01-30, +60, A | +60 |

Cột tác động net do bài tính để giải thích cầu nối. Nó **không** phải giả định rằng connector thực sẽ phát sẵn số chênh lệch. Nếu nguồn gửi after-image 95 của R02, lớp đích thay 80 bằng 95; không cộng thêm 95. Nếu nguồn dùng before/after-image hoặc cơ chế khác, mapping phải theo đúng hợp đồng của tuyến.

R13 có ngày nghiệp vụ tháng trước nhưng commit sau lúc initial hoàn tất. Nó vẫn thuộc phạm vi tháng 01 và phải tới báo cáo sau khi luồng bắt kịp. Bộ lọc `PostingDate > ngày chạy initial` sẽ làm mất dòng này; đó là nhầm ngày nghiệp vụ với mốc thay đổi.

### 4.5. Tính trạng thái qua từng vị trí

| Sau vị trí | Số khóa hiện trạng | Tổng EUR | Điều phải kiểm ngoài net |
|---:|---:|---:|---|
| 100 | 8 | 430 | R02=80, R03=-20, R04 tồn tại, R08 thuộc B |
| 101 | 8 | 445 | R02=95, không có hai bản ảnh cùng khóa trong hiện trạng |
| 102 | 9 | 485 | Có thêm R09=40 dù timestamp trùng E01 |
| 103 | 8 | 435 | R04 không còn; không tạo một dòng amount rỗng thay delete |
| 104 | 9 | 315 | R01 và R10 cùng tồn tại; -120 không phải lệnh xóa R01 |
| 105 | 9 | 315 | R08 thuộc C; tổng không đổi nhưng phân loại đã đổi |
| 106 | 10 | 340 | Trạng thái trung gian của TX_PAIR, chưa được công bố theo contract |
| 107 | 11 | 315 | Cả R11/R12 đã có, tổng trở lại nhưng count tăng hai |
| 108 | 11 | 320 | R03=-15, không còn bản -20 trong hiện trạng |
| 109 | 12 | 380 | R13=60 đã tới dù PostingDate cũ |

Cầu nối từ S0 đến S1:

```text
430 + 15 + 40 - 50 - 120 + 0 + 25 - 25 + 5 + 60 = 380 EUR
```

Các phép cộng trên mô tả **tác động thay đổi trạng thái đã chuẩn hóa**. Không lấy bảng sự kiện after-image chưa chuẩn hóa rồi SUM thành một báo cáo tài chính.

### 4.6. Oracle S1 tại B1=109

| Khóa ngắn | Amount EUR | Nhóm | Trạng thái cần chứng minh |
|---|---:|---|---|
| R01 | 120 | A | Giữ dòng gốc |
| R02 | 95 | A | Thay đúng bản 80 |
| R03 | -15 | A | Thay đúng bản -20 |
| R05 | 30 | A | Còn trong phạm vi |
| R06 | -30 | A | Còn trong phạm vi |
| R07 | 0 | A | Giữ dòng 0 hợp lệ |
| R08 | 200 | C | Đổi thuộc tính không đổi tiền |
| R09 | 40 | A | Không mất do timestamp trùng |
| R10 | -120 | A | Dòng đảo riêng, không xóa R01 |
| R11 | 25 | A | Nửa dương TX_PAIR |
| R12 | -25 | A | Nửa âm TX_PAIR |
| R13 | 60 | A | Phát sinh muộn thuộc tháng 01 |

S1 phải có 12 dòng vật lý, 12 khóa phân biệt, bảy dòng dương tổng 570, bốn dòng âm tổng -190, một dòng 0 và net **380 EUR**. R04 phải vắng mặt, không phải có mặt với amount 0.

- U_ALL: 12 khóa, 380 EUR; công ty 1000/nhóm A là 180, công ty 2000/nhóm C là 200.
- U_1000: 11 khóa của công ty 1000, 180 EUR; không nhận R08 hoặc tổng 200 EUR ngoài quyền.
- Nhóm B: không còn đóng góp 200 của R08. Nếu báo cáo vẫn hiển thị B=200, net 380 không cứu được lỗi thuộc tính.

Không lấy tổng 430 của S0 so với một đích đã bắt kịp B1 rồi sửa đích về 430. Trước tiên phải căn chỉnh hai phía về cùng ranh giới.

### 4.7. Bốn quyết định thiết kế và lý do

1. **Tách baseline B0 khỏi giờ kết thúc initial.** E01–E08 xảy ra khi initial chưa xong nhưng vẫn phải được xử lý. Bắt delta từ 02:06 chỉ vì initial kết thúc lúc ấy không chứng minh phần trước đã được giữ.
2. **Giữ khóa đầy đủ và semantics thay đổi.** R02 là cập nhật cùng khóa; R10 là khóa mới âm; E03 là xóa vật lý thử nghiệm. Một phép append chung không biểu diễn đúng cả ba.
3. **Công bố qua cổng bắt kịp B1, không qua một nhãn job thành công.** Cần initial đầy đủ, chuỗi thay đổi liên tục và trạng thái đích được đối chiếu. Trạng thái Active của flow dài hạn không đồng nghĩa lỗi hoặc đã bắt kịp. Với Datasphere, cần đọc thêm Delta Load Run: chế độ On Delta Interval chạy dài hạn, còn At Scheduled Time xử lý phần delta sẵn có rồi hoàn tất; Completed của một lượt theo lịch cũng không thay được cổng B1.
4. **Kiểm tra tập khóa, amount và thuộc tính ngoài tổng.** R11/R12 có thể cùng mất mà net vẫn đúng; R08 có thể sai nhóm mà amount vẫn 200. Bằng chứng đủ phải bắt được cả hai.

### 4.8. Hồ sơ bàn giao đầu-cuối đã điền

Sản phẩm `INIT-HANDOFF-V1/PUB1` gồm contract, snapshot S0, event manifest E01–E09, oracle S1, kết quả đối chiếu từng khóa và biên bản quyết định. Các quan sát sau là **giả lập có chủ đích**, không phải tuyên bố đã chạy trên một tenant SAP thật.

| Cổng | Given và When | Quan sát giả lập | Kết luận và cách xử lý |
|---|---|---|---|
| G1 — baseline | Đọc đủ S0 ở B0=100 theo contract | 8 khóa, 480/-50/430 EUR, field không null bắt buộc | PASS fixture initial |
| G2 — chuyển tiếp | Thu E01–E09 trong cửa sổ đã nêu | Không thiếu event; E01/E02 được phân biệt, TX_PAIR đủ hai nửa | PASS bằng chứng logic; runtime phải có định danh tương ứng thật |
| G3 — áp dụng | Dựng hiện trạng đến 109 | 12 khóa, net 380, R04 vắng, R02=95, R03=-15 | PASS cổng trạng thái mẫu |
| G4 — thuộc tính | Nhóm theo AnalysisGroup | B vẫn 200, C=0 dù net 380 | FAIL; điều tra update R08/mapping rồi chạy lại |
| G4-R — retest | Giữ E05=105 và sửa đường áp thuộc tính | A=180, B=0, C=200; R08 có một bản hiện trạng | PASS retest fixture; giữ quan sát cũ trong hồ sơ |
| G5 — replay | Từ S1 đã sửa, lặp giao nhận E01–E09 theo cơ chế hiện trạng của bộ thử | Vẫn 12 dòng/12 khóa; dương 570, âm -190, zero 1; net 380; R02=95, R08 thuộc C, R04 vắng | PASS replay fixture ở đúng chuỗi đã thử; không suy mọi connector đều tự khử lặp |
| G6 — quyền | U_1000 đọc và export PUB1 | 11 khóa/180 EUR, không có R08 hoặc tổng ngoài phạm vi | PASS fixture quyền; runtime vẫn cần thử danh tính thật được duyệt |
| G7 — công bố | Chỉ sau G1–G6 đạt và xác nhận applied đến B1 | PUB1 ghi B1=109, PublishedAt=02:09Z và phạm vi tháng 01 | Cho phép bàn giao kết quả fixture, không ký production |

**Nhánh ngoại lệ:** nếu đã nhận đến 109 nhưng chỉ áp dụng bền vững đến 105, PUB1 chưa được công bố là S1. Trạng thái kiểm chứng lúc này là chín khóa/315 EUR nếu initial và E01–E05 đã đúng; không dùng vị trí đã nhận để giả là vị trí đã commit. Khôi phục theo thủ tục được hỗ trợ, áp dụng phần còn lại và đối chiếu lại.

Retest ngoại lệ này ghi thành lượt riêng `HANDOFF-R1`: đầu vào giữ baseline S0 và durable applied=105, sau đó tiếp tục phần E06–E09 được bảo toàn, không khởi tạo lại từ một snapshot khác. Quan sát mẫu sau phục hồi là 12 dòng/12 khóa, 570/-190/380 EUR, R03=-15, R08 thuộc C, R11/R12 đều có và R13=60; giao nhận lại không đổi các kết quả ấy. Chỉ khi bằng chứng continuity và commit của tuyến thật xác nhận cùng trạng thái mới mở cổng PUB1. Nếu chỉ có kết quả tính fixture mà chưa chạy hệ thống, ghi PASS phép tính và NOT_TESTED phục hồi runtime, không điền một checkpoint thực tế giả.

**Điều kiện ký thực tế:** người quản lý nguồn xác nhận cơ chế baseline/change và quyền; người triển khai xác nhận mapping/commit/khôi phục; người kiểm thử xác nhận oracle và sai lệch; chủ báo cáo chấp nhận thời điểm công bố, độ mới và giới hạn. Đây là phân công trong bài, không phải tên role SAP chuẩn. Thiếu bằng chứng một cổng thì ghi HOLD/FAIL/BLOCKED phù hợp, không chỉ đổi câu kết luận.

## 5. Các sai lệch ranh giới cần chủ động thử

Các ca ở phần này **độc lập**, mỗi ca bắt đầu từ S0 và cùng event chuẩn trừ thay đổi được nêu. Không cộng các delta lỗi lại thành một tình huống chung.

### 5.1. Khoảng hở giữa initial và delta

Một thiết kế sai có S0 tại 100 nhưng chỉ nhận E05–E09 từ 105, bỏ E01–E04. Nó giữ R02=80 và R04=50, thiếu R09/R10. Tổng thành:

```text
430 + 0 + 25 - 25 + 5 + 60 = 495 EUR
```

Có 11 khóa: R01–R08 cộng R11/R12/R13. Sai so S1 là +115 EUR nhưng không được sửa bằng một dòng -115. Phải chứng minh nguồn của đoạn thiếu, phục hồi đúng quy trình hoặc khởi tạo lại có kiểm soát.

### 5.2. Cùng timestamp nhưng khác event

Giả sử đã nhận E01 và lưu watermark chỉ là `02:00:04.100Z`. Lần sau lọc nghiêm `ChangedAt > watermark`, E02 cùng timestamp bị bỏ. Nếu các event khác đều đúng, trạng thái cuối chỉ 11 khóa, **340 EUR**, thiếu R09.

Đổi thành `>=` có thể khiến E01 được đọc lại, nhưng không tự giải quyết semantics lặp, xóa, timestamp bị sửa hoặc snapshot ban đầu. Một lookback có tie-breaker và khử lặp chỉ hợp lệ khi được thiết kế/kiểm chứng trong khả năng nguồn; không coi sửa toán tử là một bảo đảm CDC hoàn chỉnh.

### 5.3. Baseline lai và cộng chênh lệch hai lần

Một export đọc dữ liệu sống đã lấy R02=95 nhưng các dòng khác còn giống S0. Nhóm vẫn gọi nó là B0=100. Nếu sau đó áp thêm tác động chuẩn hóa +15 của E01 và toàn bộ tác động khác, kết quả sai thành **395 EUR**, R02=110.

Một đích after-image có thể không mắc đúng lỗi số học này, nhưng không vì vậy mà export sống tự biến thành snapshot được chứng nhận. Các thay đổi xóa hoặc khóa mới trong khi phân trang vẫn cần bằng chứng riêng. Phải có cơ chế chuyển tiếp hợp lệ, không kiểm thử chỉ bằng một update tình cờ an toàn.

### 5.4. Replay bị hiểu thành phát sinh mới

Với **chuỗi tác động đã chuẩn hóa** của bộ thử, tổng tác động E01–E09 là -50 EUR. Cộng toàn bộ tác động ấy hai lần vào baseline sẽ cho `430 - 50 - 50 = 330 EUR`. Đây không phải đáp án của một bảng hiện trạng đúng.

Nếu một hệ thống append thêm nguyên S1 vào S1, sẽ có 24 dòng vật lý, 12 khóa phân biệt, net 760 EUR. Hai lỗi replay này là hai ca khác nhau, không gộp chúng. Cần định danh sự kiện/request/phiên theo tuyến và chứng minh retry không làm thay đổi hiệu quả nghiệp vụ ngoài ý muốn.

### 5.5. Đúng tổng nhưng mất dữ liệu

Bỏ cả E06/E07 làm S1 còn 10 khóa, net vẫn 380. Tổng dương còn 545, âm còn -165; thiếu cả R11 và R12. Nếu chỉ kiểm tổng ròng, cổng sai sẽ PASS.

Bỏ E05 vẫn có 12 khóa/net 380 nhưng R08 còn B thay vì C. Tổng theo nhóm sai; một dashboard có thể gán 200 EUR cho sai đơn vị kinh doanh dù số toàn bộ đúng.

### 5.6. Cắt giữa một giao dịch logic

Tại vị trí 106, tổng tạm là 340, count 10; tại 107 là 315, count 11. Contract mẫu yêu cầu TX_PAIR xuất hiện nguyên cặp, nên không chọn B1=106 để công bố một trạng thái hoàn chỉnh của giao dịch đó.

Trên sản phẩm thật, không tự cam kết transaction consistency qua nhiều object chỉ từ mô hình này. Xác minh tài liệu và khả năng đường truyền; nếu chỉ có mức nhất quán hạn chế, ghi rõ hạn chế, cổng chờ hoặc thiết kế phiên công bố phù hợp.

### 5.7. Đổi filter hoặc quyền làm checkpoint mất nghĩa

Một checkpoint thuộc công ty 1000 không chứng minh lịch sử công ty 2000 đã có ở đích. Thêm công ty 2000 vào filter không đồng nghĩa dòng R08 cũ sẽ được phát lại nếu nó không đổi sau mốc đăng ký.

Tương tự, đổi hạt khóa, thêm một field bắt buộc hoặc đổi nguồn amount có thể làm baseline cũ không còn cùng contract. Phải đánh giá ảnh hưởng, backfill/khởi tạo được hỗ trợ và nghiệm thu phạm vi mới. Không chỉ giữ cursor cũ rồi đổi tên phiên bản.

## 6. Vận hành, phục hồi và bằng chứng trong SAP

### 6.1. Theo dõi trạng thái nhưng không thay đối chiếu dữ liệu bằng trạng thái

SAP Datasphere có các trạng thái và substatus cho replication flow, trong đó có giai đoạn initial và delta. Dùng chúng để biết object đang ở bước nào; không dùng chúng làm bằng chứng duy nhất rằng các khóa trong contract đã khớp. [SAP Help: Statuses and Substatuses for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/fafc1e21bff040c386c7d691caa30915.html).

Bằng chứng cần nối được ba tầng:

1. **Nguồn:** ranh giới baseline/change, request hoặc định danh tương ứng, phạm vi nguồn và người đọc.
2. **Luồng:** run/object, trạng thái, thông báo, package/partition nếu có và điểm lỗi.
3. **Đích:** phiên bảng, số dòng/khóa, field theo khóa, dấu/tiền, điểm áp dụng và trạng thái công bố.

Một flow có nhiều object có thể tiến triển khác nhau. Trạng thái cấp flow không thay cho việc kiểm object phục vụ báo cáo. Nhãn thời gian cập nhật mới của một object không làm object còn lại tự bắt kịp.

### 6.2. Pause, resume và restart không phải ba tên cho cùng một thao tác

Tài liệu SAP về replication flow nêu rằng pause dừng việc chuyển tới đích trong khi phía nguồn vẫn theo dõi thay đổi; resume phải xử lý phần đã tích lại. Restart object bắt đầu lại từ đầu. Chọn thao tác theo tình huống và tài liệu tuyến, không thay thế chúng chỉ vì muốn làm mất cảnh báo. [SAP Help: Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html).

Phải phân biệt cả cấp flow và cấp object, cùng chế độ chạy: tài liệu hiện hành yêu cầu tạm dừng schedule khi flow chạy theo lịch, và không hỗ trợ Restart Object ở At Scheduled Time. Hồ sơ sự cố cần ghi đúng loại thao tác và khả năng tiếp tục của cấu hình thực tế trước khi quyết định phục hồi; bài không thay hướng dẫn sản phẩm bằng một lệnh restart chung.

Trong thiết kế vận hành, cần dự kiến dung lượng log/queue, thời gian dừng và tốc độ bắt kịp. Không đặt một số giờ retention chung cho mọi nguồn. Nếu nghỉ dài hơn khả năng giữ thay đổi của tuyến, cổng chứng nhận phải nhận diện được việc mất khả năng tiếp nối.

Đối với ODP, có thể dùng thông tin monitor về queue, subscription và request theo quyền được cấp. Dữ liệu monitor giúp nối bằng chứng của đúng subscriber, không phải giấy phép xóa/reset request để sửa số. [SAP Help: Operational Data Provisioning — Monitor Queues](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/79c97b708ece4d0992050964aa25742f.html).

### 6.3. Hai kịch bản sự cố phải phân biệt

**Kịch bản A — còn chuỗi thay đổi để tiếp tục.** Đích đã commit đến 105, tầng nhận thấy 109, sau đó bị lỗi. Giữ bằng chứng điểm durable và dùng chức năng phục hồi được hỗ trợ; không tự đặt applied=109. Sau phục hồi, phải đạt S1 12 khóa/380 EUR và không áp lặp E01–E05 thành nghiệp vụ mới.

**Kịch bản B — không còn bằng chứng liên tục.** Đích chỉ chứng minh đến 100 nhưng nguồn chỉ còn phần thay đổi từ 104. E01–E03 không thể khôi phục bằng cách chọn “bắt đầu ngay bây giờ”. Giữ phiên đang công bố trước đó với cảnh báo phù hợp; lập một baseline/handoff mới theo quy trình được duyệt. Chỉ thay phiên công bố sau khi bản mới đủ và đối chiếu đạt. Không xóa dữ liệu đang phục vụ chỉ để job hiển thị xanh.

Việc khởi tạo lại có thể ảnh hưởng subscriber, tải nguồn, dữ liệu đích và lịch sử kiểm toán. Phân công người duyệt, phạm vi thay thế, bản có thể quay lại và điều kiện hoàn tác. Bài không đưa lệnh reset hoặc dọn queue chung vì hành vi phụ thuộc nguồn, consumer và thủ tục được hỗ trợ.

### 6.4. Checklist thông tin cho một biên bản handoff

```text
Contract/version và phạm vi business key
Source edition/release, object, interface và consumer
Tuyến được hỗ trợ, load mode, loại target
Quyền nguồn và quyền tiêu thụ theo danh tính
Baseline identity, B0/cơ chế tương đương và tính nhất quán
Subscription/request/run/object liên quan
Semantics insert/update/delete, khóa và thứ tự/tie-breaker
Điểm received khác applied/durable và cách xác nhận
Oracle tại B1, count, tập khóa, số theo khóa và thuộc tính
Cổng công bố, độ mới, giới hạn và phiên trước cần giữ
Ca gián đoạn/replay, khả năng giữ thay đổi, thủ tục phục hồi
Kết quả thực tế, người xử lý sai lệch và quyết định có phạm vi
```

Bản chia sẻ không chứa mật khẩu, secret, token đăng nhập hoặc dữ liệu ngoài quyền người nhận. “Token vị trí nguồn” trong thiết kế không có nghĩa mọi loại token đều được gửi qua chat; phân loại dữ liệu và che thông tin nhạy cảm theo chính sách dự án.

## 7. Bộ kiểm thử nghiệm thu ranh giới

Mỗi ca dưới đây độc lập và phải giữ phiên contract, oracle, quan sát, lý do PASS/FAIL cùng kết quả retest. Khi chỉ chạy bộ tính giả lập, ghi rõ **PASS fixture**, không nhận đã kiểm chứng runtime SAP.

| Ca | Thay đổi hoặc thao tác thử | Kết quả mong đợi/cổng cần đạt |
|---|---|---|
| T01 | Nạp S0 đúng B0 | 8 dòng/8 khóa, 430 EUR, đúng từng amount và nhóm |
| T02 | Nhận E01–E09 trong lúc/sau initial rồi áp tới B1 | 12 khóa, dương 570, âm -190, zero 1, net 380 |
| T03 | E01 và E02 cùng timestamp hiển thị | Có R02=95 và R09=40; không mất E02 |
| T04 | Initial hoàn tất lúc 02:06 nhưng E01–E08 trước đó | Không có khoảng hở; vẫn đúng S1 |
| T05 | Bỏ E01, các event khác đúng | Phát hiện R02 còn 80, net 365; FAIL |
| T06 | Bỏ E02, các event khác đúng | 11 khóa, net 340, thiếu R09; FAIL |
| T07 | Bỏ E03 | 13 khóa, net 430, còn R04; FAIL |
| T08 | Bỏ E04 | 11 khóa, net 500, thiếu R10; FAIL |
| T09 | Bỏ E05 | Net vẫn 380 nhưng R08 thuộc sai nhóm B; FAIL |
| T10 | Bỏ cả E06/E07 | Net 380 nhưng chỉ 10 khóa, dương 545/âm -165; FAIL |
| T11 | Chọn mốc giữa TX_PAIR tại 106 | Không chứng nhận giao dịch hoàn chỉnh theo contract mẫu |
| T12 | Nhận đến 109, chỉ commit đến 105 | Chưa công bố S1; xác nhận trạng thái thực và phục hồi phần còn lại |
| T13 | Replay event đã xác nhận | Hiệu quả hiện trạng không đổi, vẫn đúng S1, không tự giả định từ tên CDC |
| T14 | Append nguyên S1 vào S1 | Bắt 24 dòng/12 khóa/760 EUR, không chỉ count distinct |
| T15 | R13 PostingDate tháng 01 nhưng commit 02:07 ngày 01/02 | Khi bắt kịp B1 phải có R13=60 trong báo cáo tháng 01 |
| T16 | Đổi filter từ 1000 thành 1000+2000 | Không nhận đủ lịch sử chỉ từ cursor cũ; kiểm baseline/phạm vi mới |
| T17 | Checkpoint cần từ 101 nhưng chỉ còn log từ 104 | HOLD tiếp nối; không tự nâng checkpoint, lập phương án được duyệt |
| T18 | U_1000 đọc/export bản đã đạt S1 | Đúng 11 khóa/180 EUR, không lộ R08 hoặc tổng ngoài quyền |

Có thể thêm ca master/text đổi trong lúc initial và nhiều object không đồng bộ. Kết quả mong đợi phải dựa trên contract cụ thể, không đánh dấu PASS mọi chênh lệch bằng câu “eventual consistency”. Cụm từ đó không thay cho thời hạn bắt kịp, trạng thái cảnh báo và điều kiện người dùng được dùng số.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong đối chiếu | Cách sửa có kiểm soát |
|---|---|---|
| Lấy giờ initial xong làm delta start | Bỏ thay đổi trong cửa sổ initial | Dùng cơ chế handoff hỗ trợ; chứng minh đoạn tiếp nối bằng nguồn và oracle |
| Ghép Initial Only với Delta Only rồi coi đương nhiên liên tục | Có thể hở lịch sử hoặc thiếu khóa không đổi | Đánh giá ranh giới thực, không cam kết chỉ từ hai tên job |
| Dùng timestamp duy nhất làm thứ tự tuyệt đối | Bỏ E02 hoặc đọc lặp E01 | Xác minh vị trí/tie-breaker/semantics tuyến; thiết kế ca trùng và đến muộn |
| Cộng after-image như delta tiền | Tính lại cả amount cũ lẫn mới | Áp theo khóa và loại thay đổi, kiểm amount cuối của từng khóa |
| Đồng nhất âm với delete | Mất R01/R10 hoặc bỏ điều chỉnh hợp lệ | Giữ dòng nghiệp vụ âm; delete phải theo semantics kỹ thuật xác minh |
| Đặt received bằng applied | Công bố trước khi trạng thái bền vững | Tách hai mốc; phục hồi theo xác nhận commit của công cụ |
| Chỉ so net | Không phát hiện cặp triệt tiêu và sai nhóm | So khóa, count vật lý/distinct, tổng dương/âm và field |
| Giữ checkpoint khi đổi phạm vi | Thiếu lịch sử mới thêm vào | Phiên bản hóa contract, backfill/khởi tạo hợp lệ rồi đối chiếu |
| Reset hoặc restart để cảnh báo biến mất | Có thể mất khả năng tiếp nối hoặc nạp lại không đúng | Xác định loại sự cố, quyền duyệt và thủ tục của tuyến trước thao tác |
| Dùng bản export đọc sống làm snapshot chắc chắn | Baseline lai, không có oracle đúng | Chứng minh nhất quán hoặc công bố rõ giới hạn/chọn phương án khác |
| Coi flow Active là lỗi hoặc là chứng minh đã bắt kịp | Dừng sai luồng dài hạn hoặc ký sớm | Đọc substatus/object/metrics cùng bằng chứng dữ liệu |
| Lấy mốc của một object áp cho toàn mô hình | Fact mới nhưng master/text cũ | Chốt mức nhất quán theo object và cổng công bố liên quan |

## Bài thực hành

Các bài độc lập, dùng đúng fixture INIT-HANDOFF-V1 trừ khi đề nêu biến thể. Không thao tác trực tiếp trên SAP thật để tạo lỗi.

### Bài 1 — Viết phiếu mốc không mơ hồ

Nhóm ghi: “Initial chạy 02:00–02:06, đã nhận 109, công bố 02:09.” Hãy chỉ ra ít nhất sáu thông tin còn thiếu để quyết định báo cáo đã đủ tới B1 hay chưa. Viết lại kết luận theo trường hợp đã commit đến 105 và trường hợp đã kiểm chứng đến 109.

### Bài 2 — Khoảng hở và ngày nghiệp vụ

Baseline là S0=100. Luồng sai chỉ nhận E05–E09. Tính count/net đích và liệt kê các khóa/giá trị khác S1. Vì sao không thể chữa bằng một dòng -115 EUR? Nếu nguồn vẫn có đầy đủ đoạn thiếu thì hướng phục hồi khác gì trường hợp đoạn đó đã hết khả năng truy hồi?

### Bài 3 — Một timestamp, hai thay đổi

E01/E02 cùng `02:00:04.100Z`. Sau khi nhận E01, một bộ lọc `ChangedAt > giá trị vừa nhận` bỏ E02. Các event còn lại được áp đúng. Tính net/count; viết ca Given–When–Then phát hiện lỗi và giải thích vì sao đổi sang `>=` một mình chưa đủ.

### Bài 4 — Hai tổng đúng nhưng hai loại lỗi

Đích A thiếu cả R11/R12; đích B đủ 12 khóa và amount đúng nhưng R08 vẫn nhóm B. Cả hai net 380 EUR. Hãy tính các số kiểm soát bị lệch của A và bảng nhóm của B, rồi viết điều kiện nghiệm thu không dựa riêng net.

### Bài 5 — Retry và quyền

Một bản hiện thực cộng hai lần chuỗi tác động chuẩn hóa có net -50 lên S0. Một bản khác append nguyên S1 vào S1. Tính hai tổng sai riêng biệt. Sau sửa, người U_1000 phải nhận tập khóa/count/tổng nào, và vì sao không gửi toàn S1 của U_ALL cho người này để làm bằng chứng?

### Bài 6 — Ranh giới công bố sau lỗi

Initial đã đúng. Received=109; durable applied=105. Consumer ngừng hoạt động, sau đó đội vận hành xác nhận còn đầy đủ thay đổi cần để tiếp tục. Hãy nêu trạng thái đích hiện tại, điều kiện mở lại công bố và các bằng chứng cần giữ. Làm lại quyết định nếu applied chỉ là 100 nhưng nguồn chỉ còn log từ 104; không viết lệnh reset.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Thiếu danh tính baseline/B0, mức nhất quán initial, phạm vi/phiên contract, cơ chế bảo toàn thay đổi, subscriber/run/object, semantics/khóa, điểm durable và oracle. Có thể thêm quyền, count và định danh bộ tham khảo. Applied=105 thì chưa có S1: chỉ xác nhận chín khóa/315 EUR nếu các cổng trước đã đúng; chưa công bố PUB1 như đạt B1. Nếu đã xác nhận applied=109 và đối chiếu đủ oracle, kết luận là PUB1 tái hiện S1 trong phạm vi contract tại B1=109, công bố 02:09; không nhận toàn nguồn đầy đủ tới 02:09.

**Bài 2.** Có R01–R08, R11/R12/R13: 11 khóa, 495 EUR. R02 sai 80 thay 95; R04 còn sai; thiếu R09=40 và R10=-120. Sai lệch +115 không phải một nghiệp vụ thiếu dấu âm; bù -115 phá truy vết và có thể lặp khi đoạn thiếu tới lại. Nếu còn đoạn liên tục, dùng thủ tục phục hồi của tuyến và kiểm lại trạng thái; nếu không còn, giữ phiên trước với giới hạn rõ, chuẩn bị baseline/handoff mới được duyệt và công bố sau nghiệm thu.

**Bài 3.** Thiếu R09 nên 11 khóa/340 EUR. GWT: Given S0 và E01/E02 có timestamp trùng nhưng định danh/thứ tự riêng trong contract, When initial–delta tới B1, Then R02=95 và R09=40 cùng hiện diện đúng một bản, cuối cùng 12 khóa/380 EUR. `>=` có thể đọc lặp E01; vẫn cần semantics replay, delete, tie-breaker và bằng chứng chuyển tiếp phù hợp nguồn, không chỉ đổi toán tử.

**Bài 4.** A: 10 dòng/10 khóa, dương 545, âm -165, zero 1, net 380; thiếu hai khóa nên FAIL. B: A=180, B=200, C=0 thay cho A=180/B=0/C=200; field R08 sai nên FAIL. Cổng đạt phải có 12 khóa, tập chênh rỗng, mọi amount/thuộc tính đã chọn khớp và các tổng kiểm soát đúng. Không chia/chỉnh tổng để che lỗi.

**Bài 5.** Lặp tác động chuẩn hóa: 430−50−50=330 EUR. Append S1 vào S1: 760 EUR, 24 dòng vật lý/12 khóa phân biệt. Hai biến thể không cộng dồn. U_1000 chỉ R01/R02/R03/R05/R06/R07/R09/R10/R11/R12/R13, 11 khóa/180 EUR. R08 và số ngoài quyền không được gửi để chữa khác biệt; người kiểm thử có quyền rộng có thể xác minh phần mình được phép rồi chia sẻ bằng chứng phù hợp đối tượng nhận.

**Bài 6.** Sau105 là chín khóa/315 EUR, R08 đã thuộc C; R11/R12/R13 chưa có, R03 còn -20. Tiếp tục từ trạng thái durable bằng chức năng được hỗ trợ, đạt đủ E06–E09, kiểm 12 khóa/380, R03=-15 và không replay sai trước công bố. Giữ run/object, lỗi, received/applied, subscription, đối chiếu trước/sau và quyết định. Nếu chỉ đến100 và log từ104, không chứng minh được E01–E03; HOLD tiếp nối, không nâng checkpoint. Cần kế hoạch phục hồi hoặc baseline mới có quyền duyệt, giới hạn ảnh hưởng và cổng thay phiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giờ job initial kết thúc không mặc định là B0?
2. Vì sao một vị trí đã nhận 109 chưa chứng minh trạng thái đích ở109?
3. Initial và delta chồng lấn có luôn sai không? Điều kiện nào khiến chúng có thể cho trạng thái cuối đúng?
4. Có thể dùng net bằng nhau để kết luận không mất change hay không? Chỉ ra hai phản ví dụ trong bài.
5. Khi đổi phạm vi công ty, vì sao không mặc định dùng lại checkpoint cũ?
6. Pause/resume khác restart ở mức quyết định vận hành nào, và tại sao phải kiểm tài liệu đúng tuyến?
7. Cần làm gì trước khi ghi “đầy đủ tới B1” cho một mô hình có cả fact và master?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. B0 là ranh giới nhất quán được chứng minh cho tập initial; thời gian kết thúc chỉ là lúc một hoạt động tải hoàn tất. Thay đổi có thể đã xảy ra trong thời gian đọc.
2. Có thể mới tới buffer hoặc chưa commit. Phải nối điểm durable, phiên đích và kết quả đối chiếu; ví dụ chỉ đến105 có 315 EUR chứ chưa380.
3. Không luôn sai. Một cơ chế hỗ trợ có thể dùng overlap, version/thứ tự và áp dụng idempotent để loại hiệu quả lặp. Phải chứng minh theo đúng nguồn/consumer, không tự suy từ tên CDC hoặc một ca update đơn giản.
4. Không. Mất cả R11/R12 vẫn net380; bỏ E05 vẫn net380 nhưng nhóm R08 sai. Cần tập khóa và field.
5. Các dòng tồn tại trước nhưng chưa từng đổi trong phạm vi mới có thể không được phát lại. Contract/phạm vi baseline phải được đánh giá và nghiệm thu lại.
6. Pause/resume giữ quy trình tiếp tục theo khả năng tuyến, còn restart có thể bắt đầu lại. Ảnh hưởng tới log, baseline và đích khác nhau; không dùng lệnh chung để chữa mọi lỗi.
7. Xác định ranh giới/phiên và yêu cầu nhất quán cho từng object, bằng chứng bắt kịp và ảnh hưởng phép join. Nếu không có snapshot toàn cục, phải có chính sách chấp nhận hoặc cổng chặn rõ, không nhận mọi object cùng B1 chỉ từ một flow status.

</details>

## Checklist nghiệm thu ranh giới initial–delta

- [ ] Đã chốt nguồn, edition/release, object, giao diện, consumer và load mode có căn cứ hỗ trợ.
- [ ] Baseline có định danh và mức nhất quán rõ; không dùng giờ kết thúc làm chứng minh mặc định.
- [ ] Phạm vi công ty/ngày/trường/khóa và phiên contract được giữ cùng baseline.
- [ ] Cơ chế nhận thay đổi trong lúc initial được mô tả và kiểm chứng.
- [ ] Subscriber/request/run/object trong bằng chứng thuộc đúng tuyến đang xét.
- [ ] Semantics insert/update/delete, after-image và dòng đảo âm được phân biệt.
- [ ] Có ca timestamp trùng, ngày nghiệp vụ cũ nhưng commit muộn và retry.
- [ ] Có điểm received tách khỏi durable applied và quy tắc phục hồi được hỗ trợ.
- [ ] Oracle được căn chỉnh cùng B1; không so S0 với đích S1 rồi sửa số nguồn.
- [ ] Count vật lý/distinct, tập khóa, amount theo khóa, dấu và thuộc tính đều được kiểm.
- [ ] Giao dịch/cụm object có giới hạn nhất quán được nêu đúng khả năng nguồn.
- [ ] Thay filter/khóa/field bắt buộc được đánh giá lại ảnh hưởng baseline.
- [ ] Mất khả năng tiếp nối dẫn tới HOLD/phương án mới, không tự nâng checkpoint.
- [ ] Phiên công bố trước được bảo vệ trong quá trình thử/khôi phục theo chính sách.
- [ ] Quyền đọc/export và nội dung bằng chứng phù hợp người nhận, không lộ secret.
- [ ] Kết luận tách PASS fixture, kết quả runtime thật và điều kiện ký production.

## Tài liệu tham khảo

Các nguồn sau dùng kiểm chứng khả năng sản phẩm và thuật ngữ; fixture, vị trí 100–109, cổng và số liệu là thiết kế học tập riêng. Chọn đúng tài liệu/release của hệ thống triển khai. Không suy cơ chế snapshot, transaction consistency hoặc lệnh phục hồi của mọi tuyến từ một hướng dẫn cụ thể.

1. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): load type, cảnh báo nhất quán của Delta Only và quy tắc run. Có [bản nguồn tài liệu chính thức SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md) để đối chiếu.
2. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): load mode phải được cả nguồn và đích hỗ trợ, kèm điều kiện của connection/space.
3. [SAP Help — Extracting and Replicating Data with Operational Data Provisioning Framework](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/202710d1cee84333a4f4d593324bdf51.html): provider, consumer và delta queue trong ODP.
4. [SAP Help — Replication Flow for ODP SAPI Datasources from On-Premise to SAP Datasphere](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518621673.html): một tuyến cụ thể, nguồn được phát hành, initial/delta và theo dõi; không thay thế kiểm tra prerequisite của hệ thống thật.
5. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html): pause/resume/restart và tác động lên luồng thay đổi. Có [bản nguồn tài liệu SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md).
6. [SAP Help — Operational Data Provisioning: Monitor Queues](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/79c97b708ece4d0992050964aa25742f.html): theo dõi queue, subscription, request và unit theo quyền; liên kết bằng chứng của đúng consumer.
7. [SAP Help — Statuses and Substatuses for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/fafc1e21bff040c386c7d691caa30915.html): đọc trạng thái thực thi initial/delta đúng bối cảnh, không thay cho đối chiếu dữ liệu.
