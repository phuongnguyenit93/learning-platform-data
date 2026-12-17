# Đánh giá API, tệp hoặc kết nối khác khi nguồn chính không có

> **Trọng tâm bài học:** đánh giá API, tệp hoặc connection thay thế bằng hợp đồng ngữ nghĩa, độ đầy đủ, tính nhất quán và quyền từ nguồn tới báo cáo. **Nguyên tắc cốt lõi:** đổi đường thu nhận không được âm thầm đổi câu hỏi nghiệp vụ; chỉ công bố một phiên mới sau khi chứng minh đủ tập chứng từ và cách xử lý thay đổi, không chỉ vì kết nối thành công hoặc tổng ròng khớp.

## Mục tiêu học tập

1. Phân loại lý do nguồn chính không dùng được trước khi chọn phương án khác.
2. So sánh API, tệp có kiểm soát và các kiểu kết nối bằng bằng chứng hỗ trợ thực tế.
3. Thiết kế hợp đồng về độ đầy đủ, tính nhất quán, cập nhật và quyền cho đường thay thế.
4. Kiểm chứng API nhiều trang và tệp snapshot bằng cùng một bộ chứng từ, tập khóa và tổng kiểm soát.
5. Ra quyết định chấp nhận, thử nghiệm tiếp hoặc từ chối với điều kiện và phạm vi rõ ràng.

## 1. Đổi đường lấy dữ liệu, không âm thầm đổi câu hỏi nghiệp vụ

Nhóm cần báo cáo doanh thu có thể gặp một tình huống rất thực: CDS dự kiến không được phát hành cho đường trích xuất đang chọn, extractor không có ở edition hiện tại, hoặc công cụ đích không hỗ trợ tính năng cần dùng. Phản ứng dễ gặp là tìm một API trả được vài dòng, hoặc nhờ xuất Excel rồi tiếp tục dựng dashboard.

Đọc được dữ liệu chưa đủ để thay nguồn. Nguồn thay thế phải trả lời được **cùng câu hỏi**, trên cùng tập chứng từ, cùng hạt, cùng quy tắc tiền, thời gian và quyền. Nếu chỉ đáp ứng một phần, phải ghi tên sản phẩm dữ liệu và giới hạn mới, không giữ nhãn cũ rồi che phần thiếu.

Ví dụ, báo cáo yêu cầu các dòng đã hạch toán, có số âm và dấu vết về chứng từ. Một API chỉ trả danh sách hóa đơn hiện hành không tự động thay thế được nguồn phát sinh kế toán. Tệp tổng theo khách hàng cũng không thay được dữ liệu dòng cần truy vết, kể cả tổng ngày trùng nhau.

Bài dùng dữ liệu, tên endpoint, mã hợp đồng và vai trò **giả lập để học**. Không có API chuẩn SAP nào được khẳng định chỉ vì có tên gần giống ví dụ. Các bước dưới đây là thiết kế và kiểm chứng fixture, không phải tuyên bố đã chạy trên một tenant SAP.

### 1.1. Chẩn đoán đúng từ “không có”

| Quan sát | Cần xác minh | Hành động phù hợp |
| --- | --- | --- |
| Tìm không thấy CDS trong công cụ đích | Edition/release, tên kỹ thuật, trạng thái phát hành, quyền khám phá và tính năng connection | Chốt bằng chứng trước khi kết luận nguồn thiếu |
| Có view nhưng không chọn được làm nguồn flow | View có phù hợp interface, consumer và load mode đó không | Xem đúng ma trận hỗ trợ; không coi xem trước được là được phép trích xuất |
| API trả 403 | Danh tính, scope, arrangement, quyền dữ liệu | Xử lý theo quy trình quyền; không dùng export của người quyền rộng để lách |
| Đường đọc được nhưng không có delta | Nhu cầu có bắt buộc delta không; full load có đáp ứng tải/độ mới không | Đánh giá full snapshot có kiểm soát hoặc đổi kiến trúc |
| Không đủ trường nghiệp vụ | Hợp đồng chỉ tiêu và nguồn bổ sung có cùng khóa/ngữ nghĩa không | Chứng minh mapping hoặc công bố giới hạn, không tự suy trường thiếu |
| Tích hợp được nhưng không ổn định | Giới hạn dịch vụ, mạng, quyền, schema, cửa sổ tải | Sửa vấn đề thực tế hoặc chọn đường được hỗ trợ khác |

“Không có nguồn chính” không cho phép bỏ qua các giới hạn phát hành, điều khoản truy cập hoặc phạm vi quyền. Nếu khả năng cần thiết chưa được sản phẩm hỗ trợ, phương án hợp lệ có thể là giảm tần suất, thu hẹp yêu cầu có phê duyệt, hoặc chờ một nguồn được hỗ trợ; không nhất thiết phải có một đường vòng.

## 2. Đánh giá tổ hợp nguồn–đường đọc–đích, không đánh giá một tên giao thức

Một bản ghi quyết định cần mô tả tối thiểu:

```text
Nguồn: sản phẩm + edition + release + hệ thống/client
Đối tượng: API/entity/view/extractor hoặc định nghĩa tệp
Đường truy cập: interface, phiên bản giao thức, kiểu connection
Consumer: công cụ đích, phiên bản/tính năng, loại space/storage nếu liên quan
Chế độ: full snapshot, delta có ngữ nghĩa được xác nhận, hoặc truy vấn trực tiếp
Quyền: danh tính chạy, phạm vi dữ liệu, quyền lưu/chia sẻ tại đích
Bằng chứng: tài liệu chính thức + metadata + phép thử runtime cần hoàn tất
```

Không viết “dùng OData nên có delta” hoặc “dùng JDBC nên đọc được mọi bảng SAP”. Interface chỉ là một phần của hợp đồng; quyền sử dụng, ngữ nghĩa dữ liệu và khả năng consumer vẫn cần chứng minh riêng.

SAP Datasphere công bố các tính năng theo từng connection type. Remote table, data flow, replication flow và model import không phải những tên thay thế cho nhau. Cần tra đúng connection và tính năng, rồi kiểm tra điều kiện của source/target; xem [Connection Types Delivered by SAP](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/94562426f30c475286f50a1e2b45e743.html?locale=en-US&version=LATEST).

### 2.1. Ba nhóm phương án thường gặp

| Nhóm phương án | Điểm mạnh có thể có | Bằng chứng phải tìm | Điều không được suy ra |
| --- | --- | --- | --- |
| API được phát hành cho mục đích phù hợp | Ngữ nghĩa đối tượng rõ, lọc có cấu trúc, cơ chế xác thực được tài liệu hóa | Trường/key, phiên bản, phân trang, quyền, giới hạn, tính nhất quán và cách cập nhật | Một response 200 chứng minh toàn bộ dữ liệu đã đủ |
| Tệp xuất có kiểm soát | Có thể đóng băng một tập dữ liệu để đối chiếu, dễ giữ bản đã phát hành | Người/tiến trình xuất, phạm vi, snapshot, schema, manifest, truyền nhận và cơ chế thay thế | Có CSV là tự có delta hoặc tự xóa dòng đã biến mất |
| Connection/đường tích hợp khác được hỗ trợ | Có thể đáp ứng tải, ngữ nghĩa cập nhật và giám sát tốt hơn | Cả source lẫn target, tính năng cụ thể, prerequisite và hạn chế theo release | Connector có chữ CDC hoạt động hợp lệ với mọi nguồn |

Nếu nguồn thay thế nằm ở một hệ thống khác, cần thêm độ trễ, phép biến đổi và quyền của hệ thống trung gian vào hồ sơ. Không gọi bản sao từ hôm qua là nguồn live chỉ vì truy vấn vào nó chạy tức thời.

### 2.2. Một ví dụ giới hạn sản phẩm cần hiểu đúng

Tài liệu Generic OData của Datasphere mô tả remote tables và data flows, cùng cấu hình phiên bản OData V2/V4. Không được biến thông tin đó thành cam kết replication flow hoặc delta cho mọi OData service. Đồng thời, đường on-premise dùng cho data flow có điều kiện kết nối riêng; không mở công khai endpoint chỉ để làm giống một ví dụ khác. Xem [Generic OData Connections](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/5d36f1aae68a4e59989c424a66d948c9.html?locale=en-US&state=PRODUCTION&version=cloud).

Một API nghiệp vụ, một dịch vụ extraction chuyên dụng và một analytical query có thể cùng sử dụng HTTP nhưng không có cùng hạt, phép tổng hợp, đặc tính phân trang hay cơ chế thay đổi. Phải đánh giá đối tượng cụ thể, không chỉ kiểm tra URL có mở được hay không.

## 3. Viết hợp đồng thay thế trước khi kết nối

### 3.1. Những điều kiện loại trực tiếp

Trước khi chấm điểm chi phí hay tốc độ, kiểm tra các điều kiện bắt buộc:

1. **Được phép dùng:** đối tượng và đường đọc được hỗ trợ cho tổ hợp source/consumer đã chọn; quyền truy cập và lưu bản sao được chấp thuận.
2. **Đủ ngữ nghĩa:** trường và hạt cần thiết tồn tại; số âm, hủy, trạng thái, tiền tệ và ngày không bị đổi nghĩa.
3. **Đủ tập dữ liệu:** có cách chứng minh phạm vi và sự hoàn tất; không mặc định “không có thêm response” nghĩa là đủ.
4. **Nhất quán:** có một cơ sở đối chiếu xác định cho toàn bộ lần lấy, không ghép tùy tiện nhiều thời điểm rồi gắn một snapshot.
5. **Vận hành được:** full/delta, chạy lại, xử lý thay đổi và độ trễ đáp ứng yêu cầu đã chốt.
6. **Kiểm soát quyền tại đích:** bản sao, export, log và bằng chứng không vượt quá đối tượng được phép xem.

Một phương án thiếu điều kiện bắt buộc không thể thắng bằng điểm số rẻ hoặc nhanh. Có thể ghi `NEEDS_EVIDENCE` khi chưa đủ bằng chứng; không dùng nhãn PASS cho điều chưa biết.

### 3.2. Mẫu hợp đồng dữ liệu

| Thành phần | Nội dung phải ghi | Bẫy cần tránh |
| --- | --- | --- |
| Chỉ tiêu | Định nghĩa measure, trạng thái và loại chứng từ | Lấy trạng thái hiện hành thay phát sinh trong kỳ |
| Hạt/khóa | Khóa đủ hệ thống, công ty, năm, chứng từ và dòng theo đối tượng | Dùng số chứng từ đơn lẻ làm khóa toàn doanh nghiệp |
| Phạm vi | Công ty, ledger nếu áp dụng, ngày, trạng thái và danh tính đọc | Dùng mặc định màn hình nhưng không lưu lại |
| Tiền/đơn vị | Amount đi cùng currency/unit, vai trò tiền và dấu | Đổi nhãn EUR cho một tổng hỗn hợp |
| Thời gian | Vai trò ngày, múi giờ cho timestamp, mốc dữ liệu và cutoff | Gộp PostingDate, ngày thay đổi và ngày nhận dữ liệu |
| Độ đầy đủ | Count/key set/control total, page/file manifest, lỗi bị loại | Chỉ so tổng ròng nên bỏ lọt hai dòng triệt tiêu |
| Cập nhật | Full hay delta; update/delete/đảo/hết hiệu lực được biểu diễn ra sao | Dùng append với một tệp full rồi nhân đôi tiền |
| Chạy lại | Run ID, nhận diện trùng, quy tắc bỏ bản lỗi và giữ bản tốt | Cộng lại một phần batch lỗi vào bản đã công bố |
| Schema | Kiểu dữ liệu, scale, nullability, mapping/version | Tự ép khóa có số 0 đầu sang số |
| Bàn giao | Owner, điều kiện chấp nhận, thời hạn giải pháp tạm và kế hoạch thay | Giải pháp tạm không ai chịu trách nhiệm |

`Run ID`, `Snapshot ID` và hash tệp là ba thứ khác nhau. Run ID định danh lần xử lý. Snapshot ID chỉ có ý nghĩa nhất quán nếu bên cung cấp bảo đảm nó tham chiếu một tập dữ liệu xác định. Hash xác minh byte của tệp không đổi trong truyền nhận, không chứng minh tệp đúng nghiệp vụ hoặc đủ dữ liệu.

### 3.3. Quy trình đánh giá có cổng

```mermaid
flowchart TD
    A["Chốt yêu cầu và lý do nguồn chính bị chặn"] --> B["Liệt kê phương án được phép"]
    B --> C["Tra source interface consumer và load mode"]
    C --> D{"Đủ ngữ nghĩa và quyền?"}
    D -->|Không| E["Từ chối hoặc đổi phạm vi có duyệt"]
    D -->|Có| F["Viết hợp đồng và bộ chứng từ kỳ vọng"]
    F --> G["Thử lấy đủ trang hoặc đủ tệp vào staging"]
    G --> H["So khóa số tiền chất lượng và thay đổi"]
    H --> I{"Đạt mọi cổng bắt buộc?"}
    I -->|Không| J["Giữ bản tốt và lưu lỗi để xử lý"]
    I -->|Có| K["Phê duyệt phạm vi và công bố phiên mới"]
    K --> L["Theo dõi độ mới schema và thời hạn giải pháp"]
```

Việc xác thực thành công ở bước kết nối không cho phép bỏ các cổng phía sau. Tương tự, một dataset fixture khớp chỉ chứng minh logic của fixture, chưa thay được bằng chứng nguồn và runtime thật.

## 4. Kiểm tra API như một đường thu nhận dữ liệu

### 4.1. Đọc tài liệu và metadata theo đúng mục đích

Với API được phát hành, cần tìm:

- Entity có phải dòng dữ liệu cần dùng hay chỉ là header/danh mục/tổng hợp.
- Khóa được công bố, kiểu amount/currency, các trường trạng thái và thời gian.
- Điều kiện lọc, quyền và giới hạn về lịch sử hoặc đối tượng được trả.
- Cơ chế phân trang mà API và consumer thực sự hỗ trợ.
- Có thể lấy một snapshot nhất quán không; nếu không, quy trình đối chiếu nào đủ để chấp nhận mức nhất quán yêu cầu.
- Có delta chính thức không; nếu có, cách khởi tạo, tiếp tục, hết hạn và reset theo hợp đồng.
- Update, xóa vật lý, hủy nghiệp vụ và bản ghi không còn nằm trong bộ lọc có được thông báo không.

Đối với SAP S/4HANA Cloud Public Edition, cần kiểm tra communication scenario/arrangement tương ứng đường tích hợp, không tái sử dụng tài khoản hoặc endpoint của tình huống khác chỉ vì nhận được token. Tài liệu [Communication Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2e84a10c430645a88bdbfaaa23ac9ff7.html?version=latest) mô tả mô hình cấu hình giao tiếp; mã scenario cụ thể phải lấy từ API/đường extraction đang được đánh giá.

Không đưa password, client secret, bearer token hoặc continuation token nhạy cảm vào bài bàn giao hay ảnh chụp công khai. Giữ định danh cấu hình và kết quả kiểm thử; bằng chứng chi tiết được lưu trong nơi có quyền phù hợp.

### 4.2. Phân trang là một phần của tính đúng

Giả sử API chỉ trả ba dòng mỗi trang. Nhận trang đầu 200 OK chỉ chứng minh request đó thành công. Người thu nhận vẫn phải hoàn tất chuỗi trang theo giao thức, phát hiện lỗi và đối chiếu với phạm vi đã yêu cầu.

Các kiểm tra cần có:

1. Trường sắp thứ tự là đủ duy nhất cho tập dữ liệu; xử lý khóa ghép đúng.
2. Đường tiếp tục do dịch vụ quy định được sử dụng đúng, không tự chế token hoặc suy ra trang cuối từ một con số tùy ý.
3. Bộ lọc, danh tính và mốc dữ liệu không đổi giữa các trang.
4. Có phát hiện trang lặp, khóa trùng, trang thiếu và request bị cắt do lỗi.
5. Count do dịch vụ trả được hiểu đúng: count của phạm vi nào và tại thời điểm nào.
6. Đối chiếu được tập khóa sau hợp nhất, không chỉ count vật lý hoặc tổng tiền.

Thứ tự cố định giảm một loại rủi ro nhưng **không tự tạo snapshot**. Nếu nguồn thay đổi giữa lúc lấy trang, offset có thể bỏ/mất dòng; một bản ghi có thể được cập nhật sau trang đầu và trước trang cuối. Nếu yêu cầu không chấp nhận dataset pha thời điểm, phải có cơ chế phía nguồn bảo đảm hoặc một phương án khác có bằng chứng tương đương. Thêm `$orderby` không giải quyết hết vấn đề đó.

SAP Analytics Cloud nêu yêu cầu về query parameters và phân trang cho import qua Generic OData, đồng thời nhấn mạnh khóa và thứ tự ổn định. Đây là yêu cầu của consumer đó, không phải cam kết mọi OData service tự đáp ứng; xem [Import Data Source Reference](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/4c002a6b954d43f18f3712cb10ac3cdc.html).

### 4.3. Lọc theo ngày thay đổi không tự trở thành CDC

Một request giả lập `ChangedAt >= watermark` chưa trả lời được:

- Dòng bị xóa còn xuất hiện ở đâu.
- Dòng đổi công ty/trạng thái nên rời khỏi bộ lọc có được loại khỏi đích không.
- Hai dòng có cùng timestamp được xử lý thế nào ở biên.
- Timestamp có độ chính xác, múi giờ và cam kết cập nhật nào.
- Sau sự cố, còn đủ lịch sử để chạy lại không.

Một cửa sổ chồng lấn với upsert theo khóa có thể là thành phần của thiết kế **nếu được chứng minh**, nhưng không chữa được thiếu tín hiệu xóa hoặc thiếu lịch sử. Không đặt tên “delta chuẩn SAP” cho một vòng polling tự xây.

Tài liệu [Creating a Data Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/e30fd1417e954577baae3246ea470c3f.html) hướng người dùng sang replication flow khi cần delta từ nguồn ngoài. Điều đó vẫn không cho phép chọn một connection không hỗ trợ replication flow; phải quay lại ma trận tính năng và đối tượng nguồn.

## 5. Kiểm tra tệp như một sản phẩm dữ liệu có hợp đồng

### 5.1. Tệp cần nhiều hơn một tên có chữ “final”

Một CSV gửi qua lại có thể mở được nhưng không thể nghiệm thu nếu không biết người xuất, bộ lọc và thời điểm. Tệp có kiểm soát nên đi kèm manifest độc lập với nội dung dòng:

```yaml
PackageId: EDU-SALES-S0
ContractVersion: REV-LINE-V1
SourceSystem: EDU-S4
Scope: COMPANY_1000_LEDGER_0L_POSTED
SnapshotId: EDU-S0
SnapshotAt: 2027-02-01T00:00:00Z
DataFiles:
  - sales_s0_part01.csv
  - sales_s0_part02.csv
ExpectedRows: 8
ExpectedDistinctKeys: 8
Currency: EUR
ExpectedPositive: "3150.00"
ExpectedNegative: "-350.00"
ExpectedNet: "2800.00"
SchemaVersion: "1"
LoadSemantics: FULL_SNAPSHOT_REPLACE_SCOPE
```

Đây là manifest học tập do bên xuất và bên nhận thống nhất, không phải cấu trúc mặc định do Datasphere tạo. Trong triển khai thật, bổ sung kích thước/hash thực của từng tệp và nơi bằng chứng được bảo vệ. Không ghi một chuỗi minh họa rồi coi như hash đã xác minh.

Yêu cầu bên xuất phải tạo dữ liệu theo cùng snapshot; không ghép hai tệp xuất ở hai thời điểm rồi gắn chung `SnapshotId`. Manifest tự khai chưa đủ: bên nhận vẫn cần bằng chứng hoặc kiểm soát nguồn thích hợp.

### 5.2. Chốt định dạng trước khi nạp

- Encoding, dấu phân cách, quoting và ký tự xuống dòng phải thống nhất.
- Khóa chứng từ/dòng là text nếu cần giữ số 0 đầu; không mở rồi lưu lại qua công cụ làm biến đổi khóa.
- Số tiền trong ví dụ dùng dấu chấm thập phân, không có dấu phân nhóm; parser phải kiểm định rõ, không đoán theo locale máy.
- Null khác số 0, chuỗi rỗng và literal `NULL`; cần quy ước cụ thể.
- Ngày có vai trò rõ; timestamp ghi offset/UTC và precision cần thiết.
- Mã tiền đi cùng amount; các cột bị loại để bảo vệ dữ liệu không được làm mất khóa/ngữ nghĩa bắt buộc.

SAP Datasphere có chức năng tạo local table từ CSV và chọn/biến đổi dữ liệu khi upload; xem [Creating a Local Table from a CSV File](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/8bba251c78874736963703cff56b1b74.html?locale=en-US&state=PRODUCTION&version=cloud). Tính năng nhập tệp không tự cung cấp hợp đồng snapshot, ngữ nghĩa delta hay quy trình phê duyệt ở trên.

### 5.3. Phân biệt full replace, upsert và append

**Full snapshot thay phạm vi:** phiên mới được chứng minh là toàn bộ phạm vi đã chốt. Sau khi đạt cổng, phiên mới thay phạm vi đó; dòng vắng mặt chỉ được coi là rời tập vì có bằng chứng completeness và cùng phạm vi. Không xóa dữ liệu công ty khác.

**Upsert theo khóa:** cập nhật khóa cũ và thêm khóa mới. Không tự xóa khóa vắng mặt. Phù hợp hay không phụ thuộc hợp đồng, không phụ thuộc nút upload có chạy thành công.

**Append:** thêm bản ghi. Chỉ dùng khi dữ liệu thật sự là các sự kiện mới bất biến và có cách ngăn trùng. Nạp lại toàn bộ snapshot bằng append làm sai tổng.

Không suy rằng thao tác CSV của một loại table, một phiên bản hoặc một flow tự có cả ba chế độ. Phải kiểm tra chức năng thực tế. Nếu cần staging, kiểm định và chuyển phiên có kiểm soát nhưng công cụ đang dùng không đáp ứng, ghi thiếu năng lực và chọn cách triển khai được hỗ trợ; không giả lập thao tác phá dữ liệu sản xuất bằng một chuỗi nút chưa kiểm thử.

## 6. Ví dụ hoàn chỉnh: chọn đường thay thế cho báo cáo dòng doanh thu

### 6.1. Yêu cầu và các ứng viên

Nhóm cần một dataset **phát sinh đã hạch toán theo dòng**, dùng cho báo cáo đối chiếu ngày. Trong bối cảnh học tập, nguồn chính đã bị xác nhận không khả dụng qua đường dự kiến; nhóm không được sửa view chuẩn hoặc truy cập bảng chưa được phép.

Hợp đồng `REV-LINE-V1` chốt:

```text
Hệ thống giả lập: EDU-S4; công ty: 1000; ledger: 0L
Kỳ phạm vi: PostingDate 2027-01-01 đến hết 2027-01-31
Trạng thái: POSTED, giữ dòng số âm và số 0 hợp lệ
Hạt: một dòng chứng từ của phạm vi đã định
Khóa: SourceSystem + Ledger + CompanyCode + FiscalYear + Document + Item
Measure: SignedNetEUR, lượng phát sinh có dấu bằng EUR theo contract
Snapshot: S0 hoặc S1 được chỉ rõ; không cộng các snapshot
Độ mới yêu cầu: công bố một lần mỗi ngày, trước 08:00 UTC+07
Truy vết: khóa, số tiền dòng, quyền, manifest và kết quả cổng
```

`SignedNetEUR` là tên logic của fixture, không phải trường chuẩn có trên mọi SAP API. Với dữ liệu thật, phải mapping chính xác tới trường nguồn có cùng ý nghĩa.

Ba ứng viên ban đầu:

| Ứng viên | Khả năng đã chứng minh trong giả lập | Khoảng thiếu | Quyết định ban đầu |
| --- | --- | --- | --- |
| A — API nghiệp vụ cho các dòng hiện hành | Đủ cột và khóa; phân trang ba dòng; có sắp thứ tự | Chưa có bằng chứng snapshot nhất quán; không có tín hiệu xóa cho polling | Không ký daily full production; chỉ PoC giới hạn cho tới khi giải quyết |
| B — gói CSV toàn phạm vi do tiến trình được phép tạo | Đóng băng cùng snapshot, manifest, đủ khóa/amount/currency, hai phần | Cần kiểm thử đường nhận, quyền và thao tác thay phiên | Chọn làm ứng viên giải pháp tạm cho daily snapshot |
| C — kiểu connection khác được đề xuất | Có tên trong tài liệu connector | Chưa chứng minh tổ hợp source/release/consumer, mode và đối tượng | NEEDS_EVIDENCE, không cho chạy thử bằng quyền ngoài phạm vi |

Không chọn B vì CSV “tốt hơn API”. Chọn B **trong yêu cầu và bằng chứng của tình huống này**. Nếu độ mới đổi thành dưới một phút hoặc dữ liệu vượt khả năng vận hành đã thử, quyết định phải mở lại. Nếu A có thêm cam kết snapshot và đạt đủ cổng, A có thể là phương án tốt hơn.

### 6.2. Fixture S0 và số kỳ vọng độc lập

Mọi dòng dưới đây đều có `SourceSystem=EDU-S4`, `Ledger=0L`, `CompanyCode=1000`, `FiscalYear=2027`, `Currency=EUR`, `Status=POSTED`, PostingDate trong tháng 1. Ký hiệu Rxx dùng để nói ngắn; khóa thực là tổ hợp đã chốt.

| Nhãn | Document | Item | SignedNetEUR | Ý nghĩa trong fixture |
| --- | --- | --- | --- | --- |
| R01 | 0000001001 | 001 | 1200.00 | Dòng dương |
| R02 | 0000001001 | 002 | -100.00 | Điều chỉnh có dấu âm |
| R03 | 0000001002 | 001 | 800.00 | Dòng sẽ được sửa tại S1 |
| R04 | 0000001003 | 001 | 250.00 | Một phía của cặp triệt tiêu |
| R05 | 0000001004 | 001 | -250.00 | Phía còn lại, vẫn phải giữ |
| R06 | 0000001005 | 001 | 600.00 | Dòng dương |
| R07 | 0000001006 | 001 | 0.00 | Dòng 0 hợp lệ, không phải null |
| R08 | 0000001007 | 001 | 300.00 | Dòng chỉ có tại S0 |

Kỳ vọng S0:

```text
Số dòng vật lý = số khóa phân biệt = 8
Tổng dương = 1200 + 800 + 250 + 600 + 300 = 3150.00 EUR
Tổng âm = -100 - 250 = -350.00 EUR
Tổng có dấu = 3150 - 350 = 2800.00 EUR
Số dòng 0 = 1; số dòng null amount/currency = 0
```

Giả sử API A trả ba trang theo đúng thứ tự R01 đến R08 của fixture đóng băng:

| Trang | Dòng | Số dòng | Tổng EUR |
| --- | --- | --- | --- |
| P1 | R01, R02, R03 | 3 | 1900.00 |
| P2 | R04, R05, R06 | 3 | 600.00 |
| P3 | R07, R08 | 2 | 300.00 |

Tệp B phần 1 có R01–R04: 4 dòng, 2150 EUR. Phần 2 có R05–R08: 4 dòng, 650 EUR. Hai phần của **cùng S0** hợp lại phải trả đúng tám khóa và 2800 EUR. Count và control total được tính cho toàn gói, không tự cộng thêm tổng đã ghi trong manifest như một dòng dữ liệu.

### 6.3. Những lần đọc thành công nhưng kết quả sai

**Chỉ lấy P1 và P2:** được sáu dòng, 2500 EUR. Không gọi đây là S0 đầy đủ; P3 chưa được nhận.

**Mất đồng thời R04 và R05:** còn sáu dòng, tổng vẫn 2800 EUR. Một phép đối chiếu chỉ nhìn tổng sẽ PASS sai. Key set, count, tổng dương/âm và kiểm theo khóa sẽ bắt lỗi.

**Nhận P2 hai lần rồi append:** có 11 dòng vật lý, 8 khóa, tổng 3400 EUR. Nguồn chưa phát sinh thêm doanh thu; đây là lỗi thu nhận. Có thể phát hiện trùng trong staging; chỉ loại trùng khi bản ghi cùng khóa, cùng phiên và cùng payload đúng quy tắc. Nếu cùng khóa khác payload, phải xử lý xung đột, không tùy ý giữ dòng cuối.

**Đổi currency của R03 thành null:** tổng số học có thể còn 2800, nhưng không còn bằng chứng cả tám amount là EUR. Không tự lấp EUR chỉ vì tên measure có chữ EUR; dữ liệu phải được sửa hoặc bổ sung bằng nguồn metadata có thẩm quyền theo contract.

**Lẫn một dòng công ty 2000, amount 500 EUR:** tổng thành 3300. Đây vừa là sai phạm vi vừa có thể là sự cố quyền. Không chỉ lọc nó khỏi biểu đồ rồi bỏ qua việc bản sao/staging đã nhận dữ liệu ngoài phạm vi.

### 6.4. S1: update, xóa vật lý và đảo nghiệp vụ không giống nhau

S1 là snapshot mới của cùng phạm vi tháng 1, không phải tháng mới. Các thao tác sửa/xóa trong fixture chỉ mô phỏng thay đổi của tập dữ liệu để thử đường đồng bộ, không phải hướng dẫn sửa hoặc xóa bút toán SAP đã hạch toán. Với nguồn kế toán thật, phải tuân theo cơ chế điều chỉnh/đảo và khả năng trích xuất được hỗ trợ của đúng đối tượng; không suy từ fixture rằng có thể xóa trực tiếp dòng đã ghi sổ.

- R03 giữ khóa nhưng đổi từ 800.00 thành 850.00 EUR: tác động +50.
- R08 không còn tồn tại trong snapshot nguồn: trong fixture, có bằng chứng đây là xóa vật lý; tác động -300 khi thay toàn phạm vi.
- Thêm R09, khóa Document `0000001008`/Item `001`, amount `-200.00 EUR`; đây là chứng từ điều chỉnh nghiệp vụ hợp lệ tham chiếu R01, **không phải** chỉ thị xóa R01.
- Thêm R10, khóa Document `0000001009`/Item `001`, amount `400.00 EUR`.
- Các dòng còn lại không đổi; cả R09/R10 vẫn POSTED và PostingDate trong tháng 1.

```text
S1 = 2800 + 50 - 300 - 200 + 400 = 2750.00 EUR
Số dòng S1 = 8 - 1 + 2 = 9
Tổng dương S1 = 1200 + 850 + 250 + 600 + 400 = 3300.00 EUR
Tổng âm S1 = -100 - 250 - 200 = -550.00 EUR
Tập khóa S1 = R01,R02,R03,R04,R05,R06,R07,R09,R10
```

Nếu chỉ upsert các dòng có mặt S1 vào S0 mà không xử lý vắng mặt, R08 còn sót: 10 khóa và **3050 EUR**. Nếu append toàn S1 vào S0, có 17 dòng vật lý, 10 khóa phân biệt và **5550 EUR**. Hai lỗi khác nhau, không sửa bằng cùng một thao tác “xóa trùng”.

Nếu xóa R01 chỉ vì thấy R09 tham chiếu nó, tổng S1 sai thành **1550 EUR**. Hợp đồng đang yêu cầu phát sinh có dấu, nên giữ cả dòng gốc và chứng từ điều chỉnh. Không biến quan hệ tham chiếu thành lệnh delete.

Một API chỉ trả các dòng thay đổi hiện hữu có thể cung cấp R03/R09/R10 nhưng không cung cấp việc R08 đã mất. Không thể tuyên bố đã đồng bộ đủ S1 nếu thiếu cách xử lý sự vắng mặt. Gói full snapshot B chỉ được dùng thay phạm vi vì đã có bằng chứng đầy đủ; một trang API thiếu R08 không phải bằng chứng xóa.

### 6.5. Thiết kế thu nhận và công bố cho phương án B

Quy trình logic, không phải tên chức năng mặc định của một công cụ:

```text
RECEIVE(package)
  xác minh danh tính nguồn gửi và phạm vi được phép
  kiểm schema version, danh sách đủ tệp, byte/hash và manifest
  đọc toàn bộ vào staging của RunId mới
  parse khóa text, decimal, currency và trạng thái theo contract
  chặn null bắt buộc, khóa trùng/xung đột và dòng ngoài phạm vi
  so expected key set/count/tổng dương/âm/tổng ròng của fixture
  nếu bất kỳ cổng nào lỗi:
      giữ nguyên phiên đã công bố; lưu lỗi đúng quyền; không công bố phần còn lại
  nếu mọi cổng đạt:
      tạo phiên dataset đã kiểm định và đổi con trỏ công bố có kiểm soát
      lưu manifest, kết quả kiểm, ánh xạ phiên cũ/mới và thời gian công bố
```

Trong triển khai thật, expected key set của toàn bộ production không luôn được cung cấp sẵn như fixture. Khi đó cần thiết kế kiểm soát nguồn có thẩm quyền: tổng kiểm soát độc lập, đối chiếu count theo phạm vi, cơ chế trích xuất/snapshot bảo đảm, cùng thử nghiệm đầy đủ. Không lấy count của chính tập đã bị thiếu làm bằng chứng duy nhất rằng nó đủ.

Bốn lý do thiết kế:

1. **Staging trước công bố:** tệp thứ hai có lỗi không được làm mất bản tốt mà báo cáo đang sử dụng.
2. **Thay đúng phạm vi sau completeness:** xử lý được R08 vắng mặt mà không xóa công ty hoặc kỳ khác.
3. **Giữ phiên và manifest:** người dùng đối chiếu S0 vẫn tái tạo 2800, trong khi S1 là 2750; không cộng hai phiên.
4. **Quyền theo sản phẩm dữ liệu:** danh tính kỹ thuật đọc nguồn không tự cấp mọi người dùng quyền xem toàn bộ bản sao.

Nhánh ngoại lệ mẫu: phần 2 của S1 không đến trước hạn. Lần nhận mới được đánh dấu chưa hoàn tất; báo cáo giữ bản đã công bố S0 và hiển thị rõ mốc dữ liệu cũ, không gắn timestamp của lần thử lỗi như timestamp dữ liệu mới. Nếu báo cáo bắt buộc số mới trước 08:00, ghi vi phạm SLA và báo owner theo quy trình đã duyệt; không công bố một tổng thiếu để làm xanh trạng thái.

### 6.6. Quyết định bàn giao có phạm vi

Kết luận mẫu của hồ sơ `ALT-REV-01`:

- Chọn **B cho daily full snapshot của đúng phạm vi REV-LINE-V1**, sau khi hoàn tất kiểm thử runtime, quyền và vận hành tương ứng.
- A chưa được chấp nhận cho production vì thiếu bằng chứng nhất quán và xử lý xóa, không phải vì API nói chung kém hơn CSV.
- C chưa đủ bằng chứng source/consumer; không dùng thời hạn dự án làm lý do vượt giới hạn hỗ trợ.
- B có thời hạn rà soát sau bốn tuần trong tình huống học tập; owner dữ liệu xác nhận ngữ nghĩa, owner nền tảng xác nhận tải/khôi phục, người kiểm thử độc lập xác nhận bằng chứng.
- Nếu yêu cầu đổi thành gần thời gian thực, tăng volume hoặc thêm công ty/tiền tệ, phải đánh giá lại thay vì mở rộng ngầm.

Không ký “đã vận hành trên SAP” chỉ từ các số fixture. Hồ sơ thật còn phải đính kèm tài liệu đúng phiên bản, mapping field thật, định danh arrangement/connection, quan sát runtime, giới hạn đã đo và phê duyệt quyền.

### 6.7. Phiếu nghiệm thu đầu-cuối đã điền cho ALT-REV-01

Bộ bàn giao giữ cùng nhau `REV-LINE-V1`, danh mục A/B/C, manifest S0/S1, tập khóa ở mục 6.2/6.4, kết quả cổng và quyết định ở mục 6.6. Bảng dưới là **quan sát giả lập để học cách kết luận**, không phải log chạy SAP. Các ca G3–G5 độc lập, đều bắt đầu với S0 đã công bố; G6 chỉ thực hiện sau một lần nhận đủ S1 mới.

| Cổng | Given — điều kiện | When — thao tác | Then — quan sát giả lập và quyết định |
| --- | --- | --- | --- |
| G1 — initial | Hai phần thuộc cùng EDU-S0, REV-LINE-V1, company 1000/0L | Kiểm manifest, schema rồi hợp nhất trong staging | 8 dòng/8 khóa R01–R08, dương 3150, âm -350, ròng 2800 EUR; không null bắt buộc: PASS fixture trước công bố S0. |
| G2 — replay | S0 đã được công bố; nhận lại đúng cùng package/payload | Thực hiện chính sách nhận lại theo contract | Người dùng vẫn nhận 8 khóa và 2800 EUR, không có P2 thứ hai; lưu RunId lần nhận lại mà không nhân dữ liệu: PASS replay. |
| G3 — thiếu gói | Chỉ phần đầu S1 tới, phần còn lại chưa tới | Yêu cầu hoàn tất và công bố | Cổng đủ tệp FAIL; không công bố phần đã có, U1000 vẫn đọc S0/2800 cùng nhãn thời điểm cũ. Xử lý ngoại lệ đạt nếu giữ bản tốt và ghi lỗi; không ký S1 đầy đủ. |
| G4 — đúng tổng nhưng mất dòng | Ca S0 riêng thiếu R04/R05 | So key set, count và tổng dương/âm | Ròng vẫn 2800 nhưng chỉ 6 khóa, dương 2900 và âm -100: FAIL completeness; giữ S0 đã công bố và yêu cầu lấy lại tập nguồn nhất quán. |
| G5 — thiếu currency | Gói S1 nhận đủ byte nhưng R03 thiếu currency | Parse và kiểm trường bắt buộc | FAIL dữ liệu bắt buộc dù hash đúng; không tự gán EUR, không thay S0. Khi nguồn có thẩm quyền sửa, nhận gói mới và chạy lại toàn bộ cổng bị ảnh hưởng. |
| G6 — retest cập nhật | Gói S1 mới đã đủ tệp, cùng scope và qua kiểm trường/khóa | Thay đúng phạm vi sau kiểm định | 9 dòng/9 khóa R01–R07/R09/R10; dương 3300, âm -550, ròng 2750 EUR. R08 vắng theo full snapshot, R01/R09 cùng tồn tại; chọn S0 vẫn tái tạo 2800: PASS fixture cập nhật. |
| G7 — tiêu thụ và quyền | Phiên S1 hợp lệ; hai danh tính U1000/U2000 theo mục 7.2 | Đọc, export và thử đường truy cập trực tiếp theo thiết kế | U1000 nhận đúng 9 khóa/2750, U2000 bị từ chối, không lộ raw hoặc tổng ngoài quyền. PASS chỉ khi quan sát thực tế của mọi đường thử đúng kỳ vọng này. |

Người kiểm thử giữ kết quả trước/sau và liên kết bằng chứng đúng quyền; owner dữ liệu xác nhận ngữ nghĩa, owner nền tảng xác nhận vận hành và người có thẩm quyền duyệt phạm vi. Kết luận mẫu là **PASS logic fixture của B cho daily full snapshot REV-LINE-V1**, không phải phê duyệt production. Chưa đủ bằng chứng edition/release, cấu hình nguồn/đích thật, thời gian trên volume mục tiêu hoặc quyền runtime thì ghi HOLD phần triển khai; A/C không tự thành PASS vì B đã qua ca số liệu.

## 7. Kiểm thử vận hành và các giới hạn khó

### 7.1. Độ mới, tải và chi phí

Một số mới trên dashboard có ít nhất ba thời điểm: snapshot nguồn, hoàn tất nhận và công bố. Ví dụ S1 mang mốc nguồn 00:00Z, nhận đủ lúc 00:20Z và công bố lúc 00:25Z. Tại 00:30Z, tuổi dữ liệu nguồn là 30 phút, không phải 5 phút. Khoảng từ snapshot tới công bố là 25 phút.

Cần đo trên volume và phân bố thật: số trang, số dòng, payload, thời gian nguồn xử lý, tải đồng thời và thời gian phục hồi. Không tự đặt tốc độ API từ một phép thử ba dòng. Với HTTP 429 hoặc lỗi tạm thời, tuân theo hợp đồng retry/backoff của dịch vụ và giữ lần chạy chưa hoàn tất; không tăng đồng thời không giới hạn để vượt giới hạn.

Nếu nhiều lần full load không đáp ứng cửa sổ tải, cân nhắc đường delta được hỗ trợ, snapshot cung cấp ở nguồn hoặc đổi độ mới có phê duyệt. Không dùng polling chưa chứng minh delete chỉ để giảm số request.

### 7.2. Quyền và dữ liệu được sao chép

Quyền ở nguồn có thể giới hạn kết quả của service user, nhưng không tự chứng minh mô hình quyền tại Datasphere, BW/4HANA, SAC hay file share đã tương đương. Cần quyết định ai được xem raw, staging, mô hình phân tích và export; giới hạn lưu giữ/khôi phục cũng thuộc hợp đồng.

Trong fixture, U1000 chỉ được xem công ty 1000. U2000 không có quyền xem dataset này. Người thử cần chạy cả ca được phép và bị từ chối trên đường tiêu thụ cuối, không chỉ kiểm quyền mở connection. Log lỗi không được chứa toàn bộ payload nhạy cảm chỉ để thuận tiện debug.

Việc gọi `$metadata` thành công xác nhận khả năng đọc cấu trúc trong bối cảnh đó, không chứng minh quyền đọc toàn bộ dữ liệu. Tài liệu [Troubleshooting Generic OData Connections](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4577045783.html) phân biệt kiểm kết nối/metadata với vấn đề của remote table và data flow; cần chẩn đoán đúng lớp thay vì coi mọi lỗi là thiếu quyền.

### 7.3. Schema và thay đổi hợp đồng

Nếu `Item` chuyển từ text sang số ở parser, `001` có thể thành `1`. Hai biểu diễn chỉ được chuẩn hóa khi có quy tắc được phê duyệt và không tạo va chạm. Nếu field currency biến mất, đó là thay đổi contract nghiêm trọng; không tự điền từ tên file.

Với trường mới tùy chọn, có thể bỏ qua nếu chính sách tương thích cho phép. Với thay đổi khóa, kiểu amount, ý nghĩa trạng thái hoặc delete semantics, phải tạo phiên contract và kiểm lại. Một response parse được chưa chứng minh mapping vẫn đúng.

### 7.4. Không khái quát một connector cho mọi sản phẩm

Ví dụ từ tài liệu SAP SuccessFactors Connections: SAP lưu ý khác biệt về snapshot-based pagination giữa connection chuyên dụng và Generic OData khi dùng remote tables cho dữ liệu SuccessFactors. Đây là một minh họa cụ thể vì sao phải chọn connector theo nguồn/consumer, **không phải** quy tắc rằng mọi API SAP đều có hoặc đều không có snapshot. Xem [SAP SuccessFactors Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/39df02030d4b411487bacecf9afea4e8.html?locale=en-US&state=PRODUCTION&version=cloud).

Với đường REST custom, database, object storage hoặc công cụ tích hợp khác, áp dụng cùng phương pháp: tìm tài liệu đúng source/target, rồi thử ngữ nghĩa, quyền và chế độ tải. Không thêm một tầng trung gian để che sự thiếu hỗ trợ ở tầng nguồn.

## 8. Ma trận nghiệm thu và hồ sơ bằng chứng

Các ca dưới đây độc lập, bắt đầu lại từ S0 trừ khi ghi rõ S1. Không cộng các delta của những lỗi độc lập thành một “tổng lỗi” chung.

| Mã | Điều kiện và thao tác | Kết quả bắt buộc |
| --- | --- | --- |
| T01 | Nhận đủ hai phần S0 theo manifest | 8 dòng/8 khóa; dương 3150, âm -350, ròng 2800 EUR; đúng tập khóa |
| T02 | API chỉ nhận P1/P2 | 6 dòng, 2500 EUR; chưa hoàn tất, không công bố S0 mới |
| T03 | Bỏ R04 và R05 | Tổng vẫn 2800 nhưng chỉ 6 khóa; FAIL completeness |
| T04 | Append thêm P2 vào dữ liệu đủ S0 | 11 dòng/8 khóa, 3400 EUR; phát hiện trùng, không công bố |
| T05 | Hai payload R03 khác amount trong cùng SnapshotId | FAIL xung đột; không chọn dòng cuối một cách ngầm định |
| T06 | Nạp lại đúng package S0 đã công bố | Không tăng dòng/tiền; định danh lần chạy và package được xử lý nhất quán |
| T07 | Nhận đúng full snapshot S1, thay phạm vi | 9 dòng/9 khóa, 2750 EUR; R08 không còn, R01 và R09 đều có |
| T08 | Chỉ upsert S1 lên S0 | Bắt lỗi R08 còn sót: 10 khóa, 3050 EUR |
| T09 | Append nguyên S1 sau S0 | Bắt lỗi 17 dòng/10 khóa, 5550 EUR |
| T10 | R03 có currency null hoặc amount null | FAIL dữ liệu bắt buộc; không tự điền EUR hoặc 0 |
| T11 | Phần 2 của package thiếu/hỏng byte | Giữ phiên tốt; không công bố phần 1 và không nhận timestamp mới giả |
| T12 | Một dòng công ty 2000 lẫn vào S0, +500 EUR | FAIL phạm vi/quyền, tổng 3300; xử lý bản sao ngoài phạm vi theo quy trình |
| T13 | API đổi dữ liệu giữa trang mà không có bảo đảm nhất quán | Không ký snapshot chỉ từ việc count/tổng tạm khớp; cần bằng chứng hoặc đường khác |
| T14 | Đường S1 mới lỗi khi đang có S0 đã công bố | Người dùng vẫn lấy đúng S0/2800 với nhãn thời điểm cũ; có lỗi vận hành riêng |
| T15 | U2000 thử đọc/export dataset dành cho U1000 | Bị từ chối đúng thiết kế, không lộ raw hoặc giá trị ngoài quyền |
| T16 | Parser làm mất số 0 đầu hoặc schema thiếu thành phần khóa | Chặn trước mapping/công bố; không tự sửa định danh để qua kiểm |

Bằng chứng mỗi lần thử nên gồm:

- Phiên hợp đồng, source/consumer và phạm vi quyền của người thử.
- Mốc nguồn, lần nhận, phiên công bố và bộ lọc có hiệu lực.
- Tình trạng đủ trang/tệp, count vật lý, khóa phân biệt và tập chênh khóa trong fixture.
- Tổng dương/âm/ròng, lỗi theo khóa và nguyên nhân được kiểm chứng.
- Kết quả thực tế, kỳ vọng, quyết định, người xử lý và kết quả thử lại.

Lưu bằng chứng trong nơi cùng hoặc hẹp hơn phạm vi người được phép xem. Bản tóm tắt gửi rộng chỉ cần mã ca, kết quả và liên kết có quyền; không đính raw chứng từ cho mọi người nhận.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc nguyên nhân | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chọn API vì thử GET được 200 | Chưa chứng minh đủ dòng, quyền và ngữ nghĩa | Hoàn tất contract, paging và ca completeness trước ký |
| Có CSV nên gọi đó là delta | Tệp full có thể bị append lặp, xóa không được phản ánh | Ghi rõ full/upsert/append; thử S0→S1 và replay |
| Dùng report tổng thay nguồn dòng | Không truy được R04/R05 khi bị mất | Chọn nguồn có hạt/khóa phù hợp hoặc công bố phạm vi bị giảm có duyệt |
| Dùng cùng tổng làm bằng chứng duy nhất | Hai dòng ±250 mất mà số ròng không đổi | So tập khóa, count, dương/âm và amount từng khóa |
| Đặt `$orderby` rồi coi như snapshot | Nguồn vẫn có thể thay đổi giữa các trang | Xác minh cơ chế nhất quán hoặc chọn snapshot cung cấp ở nguồn |
| Upsert full snapshot nhưng quên dòng vắng | S1 sai 3050 do giữ R08 | Chỉ thay đúng phạm vi sau khi chứng minh full completeness |
| Xóa dòng gốc khi có điều chỉnh âm | S1 sai 1550, mất lịch sử phát sinh | Giữ R01/R09 theo contract; phân biệt nghiệp vụ với delete kỹ thuật |
| Tăng quyền service user để khớp tổng | Có thể nhận thêm dữ liệu ngoài phạm vi | Đối chiếu đúng contract và quyền; không dùng tổng rộng làm chuẩn cho người hẹp |
| Đổi dấu phân cách/kiểu số bằng đoán locale | Amount hoặc khóa bị biến đổi âm thầm | Schema/parser rõ và kiểm thử round-trip/khóa trước công bố |
| Lấy hash đúng để kết luận dữ liệu đúng | Hash chỉ chứng minh byte được giữ | Bổ sung kiểm nguồn, phạm vi, count/key và control total |
| Bản mới lỗi nhưng vẫn đổi nhãn cập nhật | Người dùng tưởng dữ liệu mới và đầy đủ | Giữ timestamp phiên tốt, ghi lỗi lần thử mới riêng |
| Tên connector giống nhau nên áp mọi mode | Chọn nhầm replication flow/delta không hỗ trợ | Tra đúng feature matrix và source/target/release |

## Bài thực hành

Các bài dùng contract và fixture của mục 6; mọi số đều EUR. Các biến thể độc lập, không cộng dồn trừ khi đề yêu cầu.

### Bài 1 — Ra quyết định trước khi dựng flow

A trả đủ trường nhưng chưa có bảo đảm snapshot và không có tín hiệu delete. B là gói full snapshot được đóng băng, đủ manifest nhưng đường nhận chưa được thử. C được nhà cung cấp mô tả là “CDC connector” mà chưa có bằng chứng source/release/consumer.

1. Phương án nào nên được đưa vào kiểm thử tiếp cho yêu cầu daily snapshot, và vì sao chưa được ký production ngay?
2. Nếu yêu cầu đổi thành dưới một phút, có thể giữ nguyên quyết định không?
3. Nêu hai điều kiện loại trực tiếp mà giá rẻ không bù được.

### Bài 2 — Tổng khớp nhưng dữ liệu thiếu

Một lần lấy S0 trả R01, R02, R03, R06, R07, R08.

1. Tính tổng ròng, tổng dương/âm và số khóa.
2. Vì sao ảnh chụp tổng 2800 không đủ?
3. Viết một tiêu chí Given–When–Then bắt được lỗi.

### Bài 3 — Phân trang và replay

P2 được nhận lại sau timeout. Staging ban đầu đã có đủ P1/P2/P3, nhưng tiến trình tiếp tục append nguyên P2.

1. Tính số dòng vật lý, số khóa phân biệt và tổng mới.
2. Khi nào có thể loại một bản trùng an toàn theo contract?
3. Nếu R03 xuất hiện hai lần với 800 và 850 trong cùng S0, có được chỉ lấy giá trị cuối không?

### Bài 4 — Full snapshot không phải append

Từ S0 đã công bố, nhận toàn bộ S1 theo đúng các thay đổi ở mục 6.4.

1. Tính tổng và số dòng đúng của S1.
2. Tính tổng/số khóa nếu chỉ upsert S1 mà không xử lý dòng vắng.
3. Tính tổng/số dòng vật lý nếu append toàn S1.
4. Giải thích tại sao R09 không xóa R01.

### Bài 5 — Gói thiếu và phạm vi quyền

S0 đã được công bố. S1 chỉ nhận được phần đầu; phần còn lại chưa tới. Đồng thời, một dòng của công ty 2000 được phát hiện trong staging. U1000 chỉ được xem công ty 1000; U2000 không được xem dataset này.

1. Báo cáo nên giữ phiên nào và nhãn thời điểm nào?
2. Có được lọc dòng 2000 khỏi biểu đồ rồi coi như không có vấn đề quyền không?
3. Nêu hai bằng chứng để thử đường tiêu thụ cuối, không chỉ connection.

### Bài 6 — Ngày giờ và chất lượng công bố

Hai ca độc lập: **6a** là phiên S1 hợp lệ, snapshot nguồn tại 00:00Z, nhận đủ 00:20Z, công bố 00:25Z, người dùng xem 00:30Z. **6b** là một bản ứng viên S1 khác đang kiểm định trước công bố: tệp có hash đúng nhưng currency của R03 bị thiếu; S0 vẫn là phiên tốt đã công bố.

1. Tính tuổi dữ liệu nguồn, thời gian chờ từ nguồn tới công bố và tuổi phiên công bố.
2. Hash đúng có đủ để công bố tổng S1 không?
3. Viết nhánh xử lý lỗi mà không tự gán EUR và không phá S0.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý sáu bài thực hành</summary>

**Bài 1.** B là ứng viên phù hợp để kiểm thử tiếp trong giả định đã đóng băng được full snapshot. Chưa ký production vì còn phải kiểm đường nhận, dữ liệu, quyền, replay, lỗi và SLA trên volume thực. A vẫn thiếu bằng chứng nhất quán/delete; C thiếu tổ hợp hỗ trợ, không có điểm số nào tự bù được. Dưới một phút là thay đổi yêu cầu lớn, phải mở lại đánh giá. Hai điều kiện loại ví dụ: đường không được phép dùng; không có trường/hạt bắt buộc hoặc không chứng minh được completeness.

**Bài 2.** Có 6 khóa; dương `1200+800+600+300=2900`, âm `-100`, ròng `2800`. Thiếu R04/R05 triệt tiêu nên số ròng giữ nguyên. GWT mẫu: Given S0 phải có tám khóa, When hợp nhất kết quả thu nhận, Then tập chênh phải rỗng và count bằng 8; nếu thiếu R04/R05 thì FAIL dù net 2800. Tổng dương/âm cũng lệch so với 3150/-350.

**Bài 3.** Thêm ba dòng P2, thành 11 dòng/8 khóa, `2800+600=3400`. Chỉ loại bản trùng khi cùng khóa, cùng phiên và payload tương đương theo quy tắc đã chốt; vẫn ghi nhận retry và kiểm kết quả. 800/850 cho cùng khóa/S0 là xung đột, không tự last-write-wins. Phải xác định nguồn/phiên đúng và lấy lại nhất quán.

**Bài 4.** Đúng S1: 9 dòng/9 khóa, 2750. Upsert không xóa R08: 10 khóa, `2750+300=3050`. Append full S1: 17 dòng vật lý, 10 khóa phân biệt, `2800+2750=5550`. R09 là một dòng điều chỉnh -200 thuộc phát sinh, không phải tombstone; giữ cả R01/R09. Xóa nhầm R01 làm tổng còn 1550.

**Bài 5.** Giữ S0/2800 và mốc snapshot/công bố của S0; hiển thị lần thử S1 lỗi hoặc chưa hoàn tất riêng. Không coi lọc giao diện là giải quyết sự cố nhận dữ liệu ngoài phạm vi; cần cách ly/xử lý bản sao, log và quyền theo quy trình được duyệt. Thử U1000 đọc và export chỉ đúng phạm vi; thử U2000 bị từ chối qua cả đường truy cập trực tiếp/tiêu thụ đã thiết kế, không lộ raw hoặc tổng trái quyền.

**Bài 6.** Ca 6a: tuổi nguồn 30 phút; từ nguồn tới công bố 25 phút; tuổi công bố 5 phút. Ca 6b: hash đúng không sửa currency thiếu. Cổng dữ liệu FAIL, giữ S0 và timestamp cũ, ghi khóa R03 với lỗi thiếu đơn vị tiền trong nơi có quyền, yêu cầu nguồn có thẩm quyền sửa/bổ sung rồi tạo lần nhận mới. Không công bố một tổng được tự gán EUR hoặc lấy mốc công bố 00:25Z của ca 6a gắn cho bản lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên giao thức hoặc tên connector chưa đủ để xác nhận một đường thay thế?
2. Thứ tự ổn định và snapshot nhất quán giải quyết hai vấn đề khác nhau như thế nào?
3. Tại sao `$metadata` đọc được chưa chứng minh dữ liệu đầy đủ hoặc đúng quyền?
4. Phân biệt delete kỹ thuật, dòng điều chỉnh âm và dòng rời khỏi phạm vi lọc.
5. Khi nào sự vắng mặt trong tệp có thể dùng để thay tập hiện hành?
6. Vì sao thời gian upload không nên được hiển thị như mốc dữ liệu nguồn?
7. Cần làm gì khi giải pháp CSV tạm vượt cửa sổ tải hoặc hết thời hạn rà soát?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Cần cả source edition/release, đối tượng, interface, consumer, feature và mode; cùng giao thức có thể khác ngữ nghĩa hoặc giới hạn hỗ trợ.
2. Thứ tự ổn định giúp phân trang xác định; snapshot nhất quán giữ tập/giá trị cùng cơ sở thời điểm. Có order vẫn có thể đọc dữ liệu thay đổi giữa trang.
3. Metadata mô tả cấu trúc; chưa chứng minh quyền của entity data, bộ lọc hiệu lực, hết trang hoặc snapshot đầy đủ.
4. Delete kỹ thuật loại bản ghi theo hợp đồng cập nhật; điều chỉnh âm là dữ liệu nghiệp vụ có dấu; rời bộ lọc là thay đổi tư cách thuộc phạm vi. Chúng có thể cần thao tác khác nhau ở đích.
5. Khi tệp là full snapshot đã chứng minh đầy đủ, cùng scope/contract và phương pháp thay đúng phạm vi đã được duyệt. Tệp một phần hoặc API không trả dòng không đủ để kết luận xóa.
6. Upload chỉ là mốc xử lý tại đích; dữ liệu bên trong có thể cũ hơn. Cần tách snapshot, nhận, công bố và lần làm mới giao diện.
7. Đánh giá lại theo volume/SLA và lựa chọn được hỗ trợ; thu hẹp yêu cầu hoặc chuyển kiến trúc qua phê duyệt, không âm thầm gọi append/polling là delta hoặc bỏ kiểm dữ liệu để kịp giờ.

</details>

## Checklist nghiệm thu phương án thay thế

- [ ] Lý do nguồn chính không dùng được có bằng chứng, không chỉ dựa vào lỗi đăng nhập.
- [ ] Hồ sơ nêu source edition/release, đối tượng, interface, consumer và mode.
- [ ] Đường sử dụng và quyền lưu/chia sẻ được xác minh trước khi thu nhận.
- [ ] Hạt/khóa, trạng thái, dấu, tiền tệ và vai trò ngày đáp ứng cùng contract.
- [ ] Cơ chế phân trang/tệp và sự hoàn tất được kiểm, không dừng ở một request 200.
- [ ] Cơ sở nhất quán được chứng minh; không coi order hoặc hash là snapshot.
- [ ] Count, key set, dương/âm/ròng và dữ liệu theo khóa đều có kiểm soát phù hợp.
- [ ] Update, delete, điều chỉnh âm và rời bộ lọc được thử độc lập.
- [ ] Full replace, upsert và append được phân biệt theo đúng khả năng công cụ.
- [ ] Replay và bản nhận lỗi không nhân dòng hoặc phá phiên đã công bố.
- [ ] Timestamp nguồn, nhận và công bố được tách rõ; SLA đo trên volume thật.
- [ ] Quyền ở raw, staging, mô hình và export đã thử bằng danh tính phù hợp.
- [ ] Schema change, null bắt buộc và payload xung đột có cổng chặn.
- [ ] Owner, giới hạn, thời hạn giải pháp tạm và điều kiện đánh giá lại được ghi.
- [ ] Kết quả fixture và bằng chứng runtime SAP được phân biệt, không ký thay nhau.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ kiểm tra tính năng sản phẩm. Chọn đúng phiên bản tài liệu của môi trường triển khai trước khi áp dụng. Fixture, manifest, thuật toán cổng và các quyết định B/A/C trong bài là thiết kế học tập riêng, không phải API, schema hay quy trình mặc định SAP.

1. [SAP Help — Connection Types Delivered by SAP](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/94562426f30c475286f50a1e2b45e743.html?locale=en-US&version=LATEST): tra tính năng theo connection type và các đường source/target liên quan.
2. [SAP Help — Generic OData Connections](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/5d36f1aae68a4e59989c424a66d948c9.html?locale=en-US&state=PRODUCTION&version=cloud): remote table/data flow, phiên bản giao thức và prerequisite.
3. [SAP Help — Creating a Data Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/e30fd1417e954577baae3246ea470c3f.html): phạm vi data flow và định hướng dùng replication flow cho delta từ nguồn ngoài, với điều kiện nguồn hỗ trợ.
4. [SAP Help — Creating a Local Table from a CSV File](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/8bba251c78874736963703cff56b1b74.html?locale=en-US&state=PRODUCTION&version=cloud): khả năng nhập CSV vào local table; không thay hợp đồng snapshot/delta.
5. [SAP Help — Communication Management, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2e84a10c430645a88bdbfaaa23ac9ff7.html?version=latest): cấu hình giao tiếp theo scenario/arrangement phù hợp.
6. [SAP Help — Import Data Source Reference, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/4c002a6b954d43f18f3712cb10ac3cdc.html): yêu cầu cho Generic OData import, phân trang, khóa và thứ tự.
7. [SAP Help — Troubleshooting Generic OData Connections](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4577045783.html): phân biệt lỗi metadata, remote tables và data flows, cùng kiểm tra kết nối theo đường sử dụng.
8. [SAP Help — SAP SuccessFactors Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/39df02030d4b411487bacecf9afea4e8.html?locale=en-US&state=PRODUCTION&version=cloud): ví dụ cụ thể về khác biệt pagination giữa connection chuyên dụng và Generic OData; không khái quát sang mọi nguồn.
