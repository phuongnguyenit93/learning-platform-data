# Lập sơ đồ từ nguồn đến aDSO, CompositeProvider và Query

> **Trọng tâm bài học:** Lập bản đồ có thể lần ngược một ô Query tới từng khóa chứng từ, chỉ rõ đâu là bước nạp, đâu là lưu trữ và đâu là phép đọc ảo hay tổng hợp. **Nguyên tắc cốt lõi:** Sự tồn tại của object hoặc tổng tiền khớp không chứng minh một lần nạp đã hoàn tất; phải giữ cùng phạm vi, data cut, grain và kiểm key/payload tại đúng điểm đọc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại DataSource, transformation/DTP, aDSO, CompositeProvider và Query theo vai trò metadata, chuyển dữ liệu, persistence, virtualization và phân tích.
- Vẽ sơ đồ có mã cạnh, điểm đọc, key và điều kiện ảnh H17/N17/M17; phân biệt sơ đồ thiết kế với bằng chứng lần chạy.
- Tính số dòng, số key và tổng minor units riêng từng currency trước/sau union, join và aggregation từ fixture C17.
- Khoanh vùng cạnh đầu tiên sai khi có overlap, thiếu key, fan-out master hoặc payload sai bù trừ, thay vì chữa số cuối báo cáo.
- Truy vết ô SOUTH về C01/C02/C06 và lập hồ sơ đầu-cuối có lý do thiết kế, ngoại lệ và cổng quyết định riêng.
- Viết kết luận nghiệm thu phân biệt bảo toàn dữ liệu, chất lượng master, coverage và runtime/audience còn chưa được chứng minh.

Một sơ đồ `Nguồn → aDSO → CompositeProvider → Query` có thể đúng tên công nghệ nhưng vẫn chưa dùng được để điều tra báo cáo. Người đọc còn cần biết mũi tên nào thực sự nạp dữ liệu, dữ liệu nào đang được báo cáo, khóa nào được giữ và vì sao số dòng thay đổi giữa hai đầu. Nếu không có những thông tin đó, hai đội có thể cùng nói “đã có đủ dữ liệu” nhưng một đội đang nhìn request vừa nhận, đội còn lại đang nhìn dữ liệu active cũ.

Bài thuộc chương **Kiến trúc BW/4HANA** của **SAP_DATA_ANALYTICS**. Mục đích là theo vết chứng từ qua lớp trích xuất, lưu trữ, kết hợp và phân tích để có thể giải thích một con số báo cáo. Đường học này bổ sung cho trích xuất CDS, mô hình hóa Datasphere, BW/4HANA và tiêu thụ bằng công cụ báo cáo: mỗi công nghệ có vai trò, quyền và điểm đối chiếu riêng, không được gom thành một hộp “SAP”.

**Giới hạn thực hành:** Toàn bộ tên object, chứng từ, request, persona và thời điểm trong tình huống là tổng hợp. Bài chỉ đọc các hằng số bằng JavaScript trong bộ nhớ. Không kết nối SAP, không tạo DataSource, không chạy DTP, không activate request, không sửa aDSO, không deploy Query và không xuất dữ liệu thật. Sơ đồ và hồ sơ là sản phẩm thiết kế; không phải bằng chứng một hệ thống SAP đã được kiểm thử.

## 1. Vẽ ba loại quan hệ thay vì một loại mũi tên

### 1.1 Quan hệ thiết kế không phải bằng chứng một lần chạy

SAP mô tả data flow là đường đi của dữ liệu qua các object từ nguồn tới Query. Trong đó DataSource khai báo cấu trúc phục vụ trích xuất, transformation mô tả quy tắc chuyển trường, DTP xác định cách/phạm vi chuyển dữ liệu, còn aDSO là nơi lưu dữ liệu theo thiết kế đã chọn. Các object tham gia cả luồng giao dịch và luồng master data. Không diễn giải DataSource thành một bảng chứa các chứng từ đã nạp. [SAP Learning: Outlining the Data Flow](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/outlining-the-data-flow_e7ca1018-af16-4f69-ba13-ca8e5f420f65)

Một sơ đồ hữu ích sử dụng chú giải thống nhất:

| Ký hiệu trên bản thiết kế | Nghĩa trong bài | Bằng chứng phải bổ sung nếu kiểm hệ thống thật |
|---|---|---|
| `-- L -->` | Có bước chuyển dữ liệu đến một đích lưu | Source/target, transformation, DTP và request liên quan |
| `-- R -->` | Một object đọc dữ liệu từ object khác | Provider assignment, mapping, filter và đường đọc có hiệu lực |
| `.. O ..>` | Phụ thuộc vận hành hoặc điều kiện đủ đầu vào | Định nghĩa điều phối và lịch sử lần chạy, không chỉ thứ tự vẽ |
| Hộp `PERSIST` | Dữ liệu được lưu theo loại và settings đã xác minh | Grain, key, cập nhật và điểm đọc phù hợp |
| Hộp `VIRTUAL` | Định nghĩa tạo tập kết quả khi đọc | Phiên bản định nghĩa và nguồn thực sự được dùng |
| Hộp `ANALYTIC` | Định nghĩa lựa chọn/tính toán/phân tích | Query, biến, filter, layout, đơn vị và người đọc |

Không dùng độ dày đường nối để ngụ ý “delta”, “đã kiểm đúng” hoặc “gần thời gian thực” nếu chú giải không có và bằng chứng chưa đủ. Một đường `R` có thể đọc dữ liệu vật lý đã cũ. Một đường `L` có thể nạp thành công kỹ thuật nhưng sai phạm vi chứng từ.

### 1.2 Tách bản đồ thiết kế, bản đồ chạy và bản đồ số liệu

Giữ ba góc nhìn liên kết bằng technical ID nhưng không thay thế nhau:

- **Bản đồ thiết kế:** object nào phụ thuộc object nào, transformation/mapping nào được dùng, Query nằm trên provider nào.
- **Bản đồ lần chạy:** request nào đưa tập nào vào đích, trạng thái xử lý/activation nào đã quan sát, có lỗi hoặc phần chưa hoàn tất không.
- **Bản đồ số liệu:** đúng những khóa chứng từ nào xuất hiện ở điểm đọc; amount, currency, kỳ và thuộc tính có còn đúng không.

Ví dụ: đồ thị thiết kế có `DTP_C02` trỏ đến `ZL_CUR02`. Điều này không chứng minh request của C17 đã chạy. Một request hiển thị thành công cũng chưa chứng minh tập **reporting-visible** của C17 chứa đủ bảy dòng current. Muốn nối ba góc nhìn phải có nguồn đối chiếu cùng cut, phiên bản định nghĩa, request và readback đúng lớp.

Trong BW Modeling Tools, data flow object hỗ trợ mô tả các object và quan hệ của một kịch bản; quan hệ thành phần của provider cũng có ý nghĩa khác đường chuyển dữ liệu. Đây là công cụ tổ chức/khảo sát mô hình, không tự tạo chứng nhận đối soát. Tên chức năng và khả năng hiển thị cần chọn theo release thực tế. [SAP Help: Creating a Data Flow Object](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/0d4e35ac340c42d790aa3188bd4641a1.html?locale=en-US&state=PRODUCTION&version=latest)

### 1.3 Mỗi mũi tên phải trả lời được bốn câu

1. Đầu vào và đầu ra là tập gì, ở grain nào?
2. Quy tắc nào làm giữ, bỏ, đổi hoặc nhân dòng?
3. Dữ liệu thuộc mốc/ảnh nào, và điểm đọc có thấy ảnh đó chưa?
4. Bằng chứng nào cho phép một người khác tái lập kết luận?

Nếu chưa trả lời được câu 2, ghi `RULE_UNKNOWN`; nếu chưa có bằng chứng câu 3, ghi `CUT_UNVERIFIED`. Không điền một dấu tích xanh chung để che phần chưa biết.

## 2. Đọc đúng vai trò của từng tầng

### 2.1 Transformation và DTP là hai thành phần khác nhau

Transformation chứa mapping và quy tắc suy ra trường đích. DTP mô tả cách và tập dữ liệu được chuyển, bao gồm selection và các lựa chọn xử lý. Vì thế cần ghi cả hai trên cạnh nạp: cùng một transformation nhưng DTP chọn tháng khác có thể tạo một tập đích khác. Trong tài liệu SAP, transformation được sử dụng cùng quá trình chuyển dữ liệu; bản thân việc tồn tại mapping không đồng nghĩa một lần nạp đã xảy ra. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3)

Trong bài, cạnh `L_C` sẽ được mô tả bằng cặp `TR_C02 / DTP_C02`. Không vẽ transformation như một cơ sở dữ liệu trung gian. Mã rule, chế độ dấu, khoảng ngày và filter ledger được ghi trong hợp đồng cạnh; không suy từ tên `CUR` rằng đối tượng chắc chắn chỉ chứa tháng mới nhất.

### 2.2 Không phải mọi aDSO đều có cùng đường báo cáo

Tình huống chọn **Standard DataStore Object có Write Change Log** cho hai tập giao dịch. Đối với loại standard được tài liệu này mô tả, dữ liệu nhận vào inbound cần activation để trở thành dữ liệu active dùng cho báo cáo; key nghiệp vụ và cách cập nhật key figure là các quyết định quan trọng. Đây không phải quy tắc chung “mọi aDSO phải activate mới được đọc”. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Khi ghi một hộp aDSO, tối thiểu ghi:

| Trường mô tả | Ví dụ của bài | Vì sao cần |
|---|---|---|
| Technical object | `ZL_HIST02` | Tên diễn giải “sales history” không xác định duy nhất object |
| Loại/settings | Standard, Write Change Log, theo giả định lab | Điểm đọc và cập nhật phụ thuộc settings |
| Grain active | Một dòng chứng từ theo bảy thành phần khóa | Tránh nhầm request occurrence với giao dịch |
| Giá trị tiền | `SignedMinor`, currency riêng | Không đổi tiền chỉ vì đổi lớp |
| Điểm kiểm số | Readback phục vụ báo cáo của đúng active image | Không cộng inbound, active và change log |
| Ảnh được yêu cầu | `H17`, thuộc manifest `C17` | Một object có thể được đọc ở nhiều thời điểm khác nhau |

Các modeling properties của aDSO ảnh hưởng việc sử dụng inbound, active và change log; các loại khác có hành vi đọc khác. SAP cũng cung cấp giao diện được hỗ trợ và nêu hạn chế với việc truy cập trực tiếp bảng lõi. Vì vậy bản đồ của bài dừng ở **điểm đọc được hỗ trợ và được phép**, không chứa câu lệnh đọc trực tiếp bảng nội bộ hay sửa dữ liệu trong đó. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Phân biệt thêm hai chữ “activation”: activation của **định nghĩa object** và activation của **request dữ liệu** không phải một sự kiện. Một aDSO có định nghĩa active chưa chứng minh request C17 đã được activate. Bản đồ phải ghi rõ đang nói tới loại nào, trạng thái nào thực sự được quan sát.

### 2.3 CompositeProvider không phải một bảng nạp tiếp theo

CompositeProvider kết hợp dữ liệu từ các provider bằng union/join theo khả năng được hỗ trợ. Đây là lớp ảo hóa tạo dataset từ các provider khi đọc, không phải một bản sao dữ liệu được nạp bằng một DTP chỉ vì nó nằm phía sau aDSO. Việc đặt Query trên CompositeProvider giúp tách bề mặt báo cáo khỏi các provider bên dưới, nhưng không miễn kiểm lại mapping và ngữ nghĩa khi thay nguồn. [SAP Learning: Developing the Virtualization Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/developing-the-virtualization-layer_cb05bc87-59e8-40f3-929a-760073a456d1)

Trong sơ đồ, dùng `R_H`, `R_C` cho hai cạnh đọc vào union. Ghi tên branch và khoảng ngày, không gắn `DTP_TO_COMPOSITE`. Nếu sau này một kịch bản có extraction từ provider để nạp một đích khác, đó là một cạnh và capability riêng cần chứng minh, không được suy ra từ việc Query đang đọc được provider.

### 2.4 Query định nghĩa phép phân tích, không phải “bản active mới nhất”

BW Query xác định cách phân tích dataset của InfoProvider qua các characteristic/key figure và thành phần như filter, biến, restricted/calculated key figure hoặc cấu trúc. Vì vậy Query có thể có số dòng kết quả ít hơn rất nhiều số dòng provider mà không mất chứng từ: nó đang tổng hợp ở grain khác. Ngược lại, một tổng đúng có thể che filter, đơn vị hoặc phép tính sai. [SAP Help: Modeling Analytic Queries](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3281b40a1b8f409b9c72a0f980e14af2.html)

Bài dùng ba phép đọc độc lập của cùng hợp đồng:

- Chi tiết phục vụ kiểm chứng: đủ bảy key, payload và provenance.
- Query theo `Company, Currency, Region`: năm nhóm, có cả nhóm 0 theo hợp đồng lab.
- Query theo `Company, Currency`: hai nhóm, vẫn đại diện cùng 12 fact.

Tên Query không chứng minh giá trị biến hiệu lực, audience, data cut hoặc trạng thái cache của lần quan sát. Ghi riêng những thông tin đó trong hồ sơ; không gọi một ảnh export cũ là readback runtime hiện tại.

## 3. Chốt hợp đồng trước khi vẽ kịch bản LAB_FLOW02

### 3.1 Sản phẩm cần giải thích

Nhóm báo cáo cần số phát sinh có dấu cho tháng 10 và tháng 11/2026 của hai công ty VN10, TH10 trong sổ 0L. Họ cần đi từ một ô Region đến các dòng chứng từ đã tạo nên ô đó. Không quy đổi tiền tệ, không so doanh thu với kế hoạch, không tính số dư xuyên snapshot.

| Thành phần hợp đồng | Giá trị tổng hợp |
|---|---|
| Dataset | `SRC_SALES_C17`, bất biến cho bài |
| Data cut | `2026-12-01T02:00:00Z`, chỉ là cut đã được fixture xác nhận |
| Khoảng posting date | `[2026-10-01, 2026-12-01)` |
| System/client | S4A/100 và S4B/100; giữ system để không va key |
| Ledger | `0L` |
| Company | VN10, TH10; không suy namespace chỉ từ mã công ty |
| Grain giao dịch | Một journal item trong ảnh current được chấp nhận |
| Key | `System + Client + Ledger + Company + FiscalYear + Document + Item` |
| Payload cần bảo toàn | PostingDate, Customer, Currency, SignedMinor, ReversalRef |
| Đơn vị | Số nguyên minor units: VND scale 0; USD scale 2 trong hợp đồng lab |
| Master | `CUST_M17`, đúng sáu member theo namespace |
| Audience kiểm chứng | `TRAIN_ALL_ALLOWED`, persona tổng hợp có phạm vi hai company đã nêu |
| Rule | `RULE_SIGN02_V1` và `MAP_REGION02_V1` |
| Phiên bản đồ thị | `DEF_FLOW02_V1` |

Key source phải được xác nhận từ nguồn thực tế; bộ bảy trường là lựa chọn của lab, không được gọi là primary key mặc định của mọi CDS hoặc bảng SAP. FiscalYear, Document và Item được giữ dạng chuỗi. Amount 0 vẫn có key. Chứng từ đảo có key riêng và dấu đã nằm trong dữ kiện được chuẩn hóa, không xóa chứng từ gốc rồi tiếp tục cộng cả hai.

Cut C17 cũng không có nghĩa nguồn SAP luôn cấp snapshot đồng nhất xuyên nhiều object. Khi chuyển thiết kế ra ngoài lab, người kiểm cần bằng chứng nguồn có thể tái lập cùng phạm vi và mốc. Thiếu khả năng đó thì đánh dấu chưa chứng minh consistency, không tự chọn giờ gần nhau để thay thế.

### 3.2 Hai nhánh lưu trữ có ranh giới không chồng và không hở

- `ZL_HIST02` yêu cầu H17: `2026-10-01 ≤ PostingDate < 2026-11-01`, năm dòng.
- `ZL_CUR02` yêu cầu N17: `2026-11-01 ≤ PostingDate < 2026-12-01`, bảy dòng.
- Cả hai nhánh cùng ledger 0L, company và system/client thuộc hợp đồng.
- Hai ảnh H17/N17 cùng thuộc C17; “history” không có nghĩa được phép dùng ảnh bất kỳ cũ hơn.

Dùng khoảng nửa mở là quy ước rõ của lab, không phải tuyên bố về cú pháp hoặc boundary mặc định của mọi màn SAP. Cần dịch sang selection của đối tượng thật và kiểm riêng ngày biên. Xử lý múi giờ cũng phải dựa kiểu trường: PostingDate trong fixture là ngày, còn cut là instant UTC; không tự cộng bảy giờ vào một ngày lịch không có thành phần giờ.

Ranh giới tháng chỉ dùng để minh họa union hai tập rời nhau. Kiến trúc thật có thể không cần hai aDSO theo tháng. Không tạo thêm lớp lưu chỉ để sơ đồ trông đầy đủ; ở bài này hai lớp giúp người học kiểm chồng/hở phạm vi bằng key.

### 3.3 Những trường không được dùng thay bằng chứng

- `C17`, `H17`, `N17` là nhãn manifest tổng hợp, không phải chữ ký hệ thống.
- `LAB_REQ_H17` hay `LAB_REQ_N17` trong bản thiết kế là chỗ dành cho bằng chứng; không được trình bày như request đã chạy.
- Trạng thái `Completed` một bước nạp không bằng `PASS_DATA`.
- Query trả tổng của TRAIN_ALL không chứng minh người chỉ được VN10 có quyền tương tự.
- Tệp kết quả đẹp không chứng minh đủ trang, đúng runtime definition hoặc đúng cut.

## 4. Bộ dữ liệu để tự dựng sơ đồ và số đối chiếu

### 4.1 Mười bốn dòng nguồn, mười hai dòng trong sản phẩm

Mọi dòng có Client=100, FiscalYear=2026. `SIGNED` nghĩa rawMinor đã có dấu; `ABS_DC` dùng độ lớn không âm và chỉ báo `D/C` theo **hợp đồng tổng hợp của dòng**, không phải quy tắc phổ quát cho debit/credit SAP. Nhãn H/C/X chỉ để đọc bảng, không nằm trong key nghiệp vụ.

| ID | System | Ledger | Company | Document/Item | PostingDate | Customer | Mode | RawMinor | DC | Currency | ReversalRef |
|---|---|---|---|---|---|---|---|---:|---|---|---|
| H01 | S4A | 0L | VN10 | 000101/001 | 2026-10-10 | C01 | SIGNED | 1000000 | — | VND | — |
| H02 | S4A | 0L | VN10 | 000101/002 | 2026-10-10 | C01 | SIGNED | -200000 | — | VND | — |
| H03 | S4A | 0L | VN10 | 000102/001 | 2026-10-31 | C99 | SIGNED | 0 | — | VND | — |
| H04 | S4A | 0L | TH10 | 000201/001 | 2026-10-20 | C03 | SIGNED | 12345 | — | USD | — |
| H05 | S4A | 0L | TH10 | 000202/001 | 2026-10-21 | C03 | SIGNED | -345 | — | USD | 000201/001 |
| C01 | S4A | 0L | VN10 | 000301/001 | 2026-11-03 | C02 | ABS_DC | 500000 | D | VND | — |
| C02 | S4A | 0L | VN10 | 000302/001 | 2026-11-10 | C02 | ABS_DC | 100000 | C | VND | — |
| C03 | S4A | 0L | VN10 | 000303/001 | 2026-11-15 | C04 | ABS_DC | 200000 | D | VND | — |
| C04 | S4A | 0L | TH10 | 000401/001 | 2026-11-08 | C03 | SIGNED | 2500 | — | USD | — |
| C05 | S4A | 0L | TH10 | 000402/001 | 2026-11-28 | C04 | SIGNED | 0 | — | USD | — |
| C06 | S4A | 0L | VN10 | 000304/001 | 2026-11-30 | C02 | ABS_DC | 50000 | D | VND | — |
| C07 | S4B | 0L | VN10 | 000301/001 | 2026-11-03 | C02 | SIGNED | 300000 | — | VND | — |
| X01 | S4A | 2L | VN10 | 000801/001 | 2026-11-03 | C01 | SIGNED | 900000 | — | VND | — |
| X02 | S4A | 0L | VN10 | 000901/001 | 2026-12-01 | C01 | SIGNED | 700000 | — | VND | — |

H05 tham chiếu H04 nhưng là một giao dịch riêng. Bài không suy thêm rằng amount đảo phải bằng toàn bộ hóa đơn gốc; đây là liên kết điều chỉnh tổng hợp được hợp đồng cung cấp. Không đổi H05 thành +345 và không loại H04 khi giữ H05.

C01 và C07 có cùng client/ledger/company/year/document/item nhưng khác System. Nếu bỏ System, có thể làm mất một dòng hợp lệ. X01 và X02 phải được giải trình là ngoài phạm vi, không đưa vào nhóm “dòng lỗi” rồi tự sửa ledger hoặc posting date.

### 4.2 Sáu member master tại M17

Master `ZL_CUST02` của lab có grain `System, Client, Company, Customer`. Region là thuộc tính, không phải một phần danh tính customer.

| ID master | System | Client | Company | Customer | Region |
|---|---|---|---|---|---|
| M01 | S4A | 100 | VN10 | C01 | NORTH |
| M02 | S4A | 100 | VN10 | C02 | SOUTH |
| M03 | S4A | 100 | VN10 | C04 | NORTH |
| M04 | S4B | 100 | VN10 | C02 | CENTRAL |
| M05 | S4A | 100 | TH10 | C03 | EXPORT |
| M06 | S4A | 100 | TH10 | C04 | EXPORT |

H03 không có master C99. Hợp đồng yêu cầu giữ nguyên fact, đánh dấu `NO_MASTER`, Region hiển thị `UNASSIGNED` của lab. Đây là phân loại chất lượng riêng: giữ fact đúng không có nghĩa chất lượng vùng đã đạt. Không tự thêm C99 vào master hoặc gán nó sang NORTH để đạt một báo cáo “sạch”.

Trong CompositeProvider minh họa, đây là một **left join tường minh giữa các provider của lab** sau union. Không gọi phép join này là cách duy nhất BW dùng master data, cũng không đồng nhất nó với navigation attribute tự động của InfoObject. Nếu mô hình thật dùng quan hệ master data khác, phải ghi đúng technical objects, ngữ nghĩa thời gian và đường tiêu thụ đó.

### 4.3 Tự tính trước khi xem oracle

1. Chuẩn hóa SignedMinor từng dòng, chỉ lấy 0L trong khoảng hai tháng.
2. Tách H17/N17 bằng PostingDate; giữ mọi khóa đầy đủ.
3. Tính count và tổng riêng VND, USD ở mỗi nhánh.
4. Union hai nhánh rồi kiểm một dòng mỗi key.
5. Ghép master theo đủ bốn trường; kiểm payload fact không đổi.
6. Nhóm Company/Currency/Region, giữ count đóng góp `SourceRows`.
7. Bỏ Region khỏi layout, tính lại các nhóm Company/Currency.

Đầu ra đúng ở tầng này là một tập kiểm được, không phải chỉ một cặp tổng. Cần giữ cả hai dòng 0, H05 âm, C02 âm sau chuẩn hóa và namespace S4B của C07.

## 5. Bản đồ object và hợp đồng từng cạnh

### 5.1 Sơ đồ có chú giải lưu trữ và đọc

Sơ đồ Mermaid sau thể hiện cùng thiết kế của bản text phía dưới; các nhãn L là nạp vào persistence, còn R là quan hệ đọc. Các hộp TR/DTP chỉ mô tả mapping/selection của cạnh, không phải kho dữ liệu và không biểu thị một lần thực thi đã xảy ra.

```mermaid
flowchart TD
    SRC["SRC_SALES_C17: nguồn tổng hợp 14 dòng"]
    DSH["DS_H02: cấu trúc trích xuất"]
    DSC["DS_C02: cấu trúc trích xuất"]
    LH["TR_H02 / DTP_H02: rule và selection tháng 10"]
    LC["TR_C02 / DTP_C02: rule và selection tháng 11"]
    HIST["ZL_HIST02: PERSIST - active H17, 5 key"]
    CUR["ZL_CUR02: PERSIST - active N17, 7 key"]
    MS["CUST_M17: nguồn master 6 member"]
    DSM["DS_M02: cấu trúc master"]
    LM["TR_M02 / DTP_M02: mapping và chuyển master"]
    MASTER["ZL_CUST02: PERSIST - master M17"]
    U["U02: VIRTUAL union - 12 dòng, 12 key"]
    J["J02: VIRTUAL left join đủ namespace - 12 dòng"]
    CP["CPL_NET02: bề mặt output VIRTUAL, không lưu bản sao"]
    Q["QL_NET02: ANALYTIC - V1 năm nhóm, V2 hai nhóm"]
    OUT["Consumer: đúng scope và audience được phép"]
    SRC --> DSH
    SRC --> DSC
    DSH --> LH
    DSC --> LC
    LH -->|L_H: yêu cầu ảnh H17| HIST
    LC -->|L_C: yêu cầu ảnh N17| CUR
    MS --> DSM
    DSM --> LM
    LM -->|L_M: yêu cầu ảnh M17| MASTER
    HIST -->|R_H: đọc active H17| U
    CUR -->|R_C: đọc active N17| U
    U -->|R_U: giữ full key và payload| J
    MASTER -->|R_M: master duy nhất theo key| J
    J --> CP
    CP -->|R_Q: filter và aggregation cùng hợp đồng| Q
    Q --> OUT
```

Các node U02/J02 và bề mặt CP là ba cách mô tả nội bộ/đầu ra của **cùng** CompositeProvider trong lab, không phải ba object nạp nối tiếp. Data cut C17 và việc liên kết H17/N17/M17 là điều kiện kiểm chứng O của toàn bộ đường đọc; các mũi tên không xác nhận runtime hay quyền thật. Query đổi grain nên năm nhóm V1 không có nghĩa chỉ còn năm chứng từ.

```text
SRC_SALES_C17: ảnh nguồn bất biến 14 dòng
  |
  +-- DS_H02 -- [TR_H02 / DTP_H02, L_H] --> ZL_HIST02 [PERSIST, active H17]
  |                                              |
  +-- DS_C02 -- [TR_C02 / DTP_C02, L_C] --> ZL_CUR02 [PERSIST, active N17]
                                                 |
                    ZL_HIST02 -- R_H --+           |
                                      +--> U02 <--+-- R_C
                                      |    [VIRTUAL: union hai branch]
CUST_M17 -- DS_M02 -- [TR_M02/DTP_M02] --> ZL_CUST02 [PERSIST, master M17]
                                      |                  |
                                      +-- R_U --> J02 <--+-- R_M
                                                  [VIRTUAL: left join đủ key]
                                                          |
                                                  CPL_NET02 [VIRTUAL]
                                                          |
                                                         R_Q
                                                          |
                                                  QL_NET02 [ANALYTIC]
                                                          |
                                                  Consumer đúng audience

Điều kiện O: H17, N17 và M17 cùng hồ sơ C17 trước khi nghiệm thu J02/Query.
```

Các dấu gạch đứng trong bản text chỉ giúp bố cục; cạnh có mã mới là quan hệ có hợp đồng. `U02` và `J02` là node logic trong bản thiết kế CPL_NET02, không phải hai bảng trung gian có request nạp riêng. `PERSIST` diễn tả thiết kế lưu, không chứng minh đã có dữ liệu vật lý trong một tenant.

### 5.2 Bảng inventory ngắn

| Object/node | Vai trò | Grain/điểm kiểm của lab | Không được suy ra |
|---|---|---|---|
| DS_H02, DS_C02 | Metadata đầu vào trích xuất | Cấu trúc field tại handoff | Có “bảng DataSource 12 dòng” |
| TR_H02, TR_C02 | Mapping và chuẩn hóa dấu | Rule theo từng source contract | Mọi source đều dùng cùng công thức dấu |
| DTP_H02, DTP_C02 | Cách/phạm vi nạp | Selection, source/target và run evidence | Chạy DTP đồng nghĩa request đã visible |
| ZL_HIST02 | Lưu H17 | 5 semantic key, active readback | Mọi history source của hệ thống đã được phủ |
| ZL_CUR02 | Lưu N17 | 7 semantic key, active readback | Chữ CUR bảo đảm dữ liệu mới |
| ZL_CUST02 | Lưu master M17 | 6 member key duy nhất | Master không cần đối chiếu riêng |
| U02 | Union hai nhánh rời nhau | 12 key, đủ payload chuẩn hóa | Union sẽ tự chữa overlap hoặc khác đơn vị |
| J02 | Làm giàu bằng master | 12 dòng, 11 match, 1 NO_MASTER | Left join tự bảo đảm một dòng mỗi fact |
| CPL_NET02 | Bề mặt provider | Chi tiết cùng DEF_FLOW02_V1 | Có một bản copy lưu ở CompositeProvider |
| QL_NET02 | Phân tích tập đã chọn | 5 nhóm hoặc 2 nhóm tùy query shape | Count nhóm phải bằng count fact |

Không lấy tên node logic làm technical ID thật. Khi lập hồ sơ thật, cần ghi system, package/namespace và phiên bản object đủ để phân biệt đối tượng trùng tên ở landscape khác.

### 5.3 Ledger của các cạnh: nơi dễ mất thông tin nhất

| Cạnh | Input → Output | Quy tắc phải đọc được | Kiểm số kỳ vọng |
|---|---|---|---|
| L_H | Source handoff → ZL_HIST02/H17 | Scope 0L, tháng 10, giữ key/payload, SIGNED giữ dấu | 5 key; VND800000, USD12000 minor |
| L_C | Source handoff → ZL_CUR02/N17 | Scope 0L, tháng 11; ABS_DC chỉ D/C hợp lệ; giữ SIGNED | 7 key; VND950000, USD2500 minor |
| L_M | Master source M17 → ZL_CUST02 | 6 member theo đủ namespace; Region không null trong fixture | 6 key; không có key C99 |
| R_H/R_C | Active H17/N17 → U02 | Mapping cùng output schema; hai branch không giao key | 12 dòng/12 key; VND1750000, USD14500 |
| R_M/R_U | U02 và M17 → J02 | Left join đủ System/Client/Company/Customer | 12 dòng; 11 MATCHED, 1 NO_MASTER |
| R_Q | CPL_NET02 → Query shape V1 | Scope và audience cố định; nhóm có Region | 5 nhóm; SourceRows hồi 12 |
| R_Q2 | Cùng provider → Query shape V2 | Bỏ Region, không đổi scope/audience | 2 nhóm; 8 VN10 fact và 4 TH10 fact |

Đếm 11 matched không có nghĩa master phải có 11 member: nhiều fact cùng dùng một customer. Đếm 6 master không có nghĩa 6 nhóm báo cáo; Region có thể được dùng chung và member chưa dùng cũng cần kiểm uniqueness trước khi cho phép join.

## 6. Điểm đọc, số đối chiếu và cách khoanh vùng sai lệch

### 6.1 Bảng control không cộng các lớp vào nhau

| Điểm đọc của ca đúng | Dòng | Key nghiệp vụ phân biệt | VND minor | USD minor |
|---|---:|---:|---:|---:|
| Selected source C17 | 12 | 12 | 1750000 | 14500 |
| H17 active | 5 | 5 | 800000 | 12000 |
| N17 active | 7 | 7 | 950000 | 2500 |
| U02 union | 12 | 12 | 1750000 | 14500 |
| J02 enriched detail | 12 | 12 | 1750000 | 14500 |
| Query V1 | 5 nhóm | 5 group key | 1750000 | 14500 |
| Query V2 | 2 nhóm | 2 group key | 1750000 | 14500 |

Source, H17/N17 và provider là những biểu diễn của cùng giao dịch ở các lớp khác nhau. Không cộng 12 source + 12 aDSO + 12 provider để báo 36 giao dịch. Không cộng tiền VND với USD. `14500` USD minor nghĩa 145,00 USD theo scale đã chốt; không phải 14.500 USD và không phải 14.500 VND.

Query V1 có số liệu cụ thể:

| Company | Currency | Region | NetMinor | SourceRows |
|---|---|---|---:|---:|
| VN10 | VND | NORTH | 1000000 | 3 |
| VN10 | VND | SOUTH | 450000 | 3 |
| VN10 | VND | CENTRAL | 300000 | 1 |
| VN10 | VND | UNASSIGNED | 0 | 1 |
| TH10 | USD | EXPORT | 14500 | 4 |

`SourceRows` là count đóng góp do lab quy định, không phải một metric tự có của mọi BW Query. Muốn dùng một key figure đếm trong mô hình thật, phải kiểm định nghĩa và cách tổng hợp. Có thể thêm một key figure hằng 1 đúng grain chi tiết trong thiết kế được duyệt, nhưng bài không cấu hình nó lên SAP và không coi SUM của một count đã aggregate là lúc nào cũng đúng.

### 6.2 “Đến aDSO rồi” chưa xác định được lỗi ở đâu

Giả sử hồ sơ nêu source N17 có 7 key, request nạp báo đã nhận 7 record, nhưng điểm active phục vụ báo cáo chỉ có 6 key, thiếu C06. Khi ấy:

- H17 có thể vẫn đúng 5 key.
- U02/J02 chỉ có 11 key và VND1700000, thiếu 50000; USD vẫn 14500.
- Đầu tiên cần đối chiếu request, trạng thái dữ liệu/activation và đúng điểm đọc N17, không lập tức sửa công thức Query.
- Đây là giả định quan sát của lab, chưa xác nhận một nguyên nhân SAP cụ thể. Không tự ghi “activation thất bại” nếu chỉ có readback thiếu dòng.

Một trường hợp khác: N17 active có đủ 7 key, U02 có 12, J02 lại 16. Sai lệch đầu tiên nằm trên cạnh làm giàu. Nếu predicate bỏ System, C02/S4A và C02/S4B trở thành hai đối tác cho bốn fact có liên quan. Tổng VND tăng lên 2500000. Không xử lý bằng cách chạy DTP lại; việc đó không chữa join và có thể tạo thêm vấn đề vận hành.

### 6.3 Count bằng nhau cũng chưa đủ

Sửa C01 từ 500000 thành 510000 và C02 từ −100000 thành −110000. Cả hai cùng thuộc SOUTH, nên count chi tiết, tổng VND, số nhóm và tổng SOUTH đều giữ nguyên. Chỉ cổng so payload từng key với nguồn độc lập phát hiện hai thay đổi sai.

Nếu H03 bằng 0 bị lọc, tiền hai currency vẫn đúng nhưng key thiếu. Nếu H03 xuất hiện hai branch, tiền cũng không đổi nhưng có một bản sao dư. Bởi vậy cần ba phép kiểm khác nhau:

1. **Key coverage:** thiếu/thừa key nào?
2. **Multiplicity:** một key xuất hiện bao nhiêu lần?
3. **Payload:** trên key chung duy nhất, thuộc tính và số tiền có giống chuẩn không?

Không lấy `DISTINCT` làm bước sửa mặc định. Hai giao dịch hợp lệ có cùng số tiền không phải bản sao. Một bản sao bằng 0 cũng là sai grain dù không ảnh hưởng tổng.

### 6.4 Query khác scope không tự chứng minh pipeline lỗi

Query chỉ lấy tháng 11 có expected riêng: 7 fact, VND950000/USD2500. Nếu người kiểm đem nó so với C17 hai tháng thì đó là so khác context. Phải chốt lại filter/biến hiệu lực rồi dựng expected tương ứng, không nạp lại tháng 10 để “chữa” một filter Query đang chủ ý chọn tháng 11.

Tương tự, zero suppression làm một nhóm 0 không hiện trên màn hình không tự chứng minh dữ liệu aDSO đã mất. Đối với hợp đồng V1 của lab, nhóm UNASSIGNED vẫn cần hiện nên output bốn nhóm là không đạt **hợp đồng hiển thị**; muốn kết luận lỗi lưu trữ phải đọc đúng điểm chi tiết. Cổng chất lượng cũng chưa đạt vì H03 vẫn thiếu master.

## 7. Oracle tự chứa: kiểm sơ đồ bằng các tập dữ liệu trong bộ nhớ

Oracle dưới đây không giả lập engine BW. Nó chứng minh các con số và điều kiện của **LAB_FLOW02** cho các ca đã nêu: chuẩn hóa dấu, partition H/N, union, join và Query grouping. Nó không chứng minh delta, activation, request rollback, authorization, cache, optimizer hay tính nhất quán giao dịch của SAP.

Mọi “active image” trong code chỉ là một mảng đã cung cấp. Việc clone mảng không phải snapshot của hệ thống nguồn. Chạy mã chỉ in kết quả ra console, không đọc file, gọi network hoặc ghi cơ sở dữ liệu.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const eq = (a,b,label) => assert(JSON.stringify(a)===JSON.stringify(b),label);
const clone = x => structuredClone(x);
const keyCols = ['system','client','ledger','company','year','document','item'];
const payloadCols = ['date','customer','currency','signedMinor','ref'];
const validText = x => typeof x==='string' && x.length>0;
const key = r => JSON.stringify(keyCols.map(c=>r[c]));
const mk = (id,system,ledger,company,document,item,date,customer,mode,raw,dc,currency,ref='') =>
  ({id,system,client:'100',ledger,company,year:'2026',document,item,
    date,customer,mode,raw,dc,currency,ref});
const raw = [
  mk('H01','S4A','0L','VN10','000101','001','2026-10-10','C01','SIGNED',1000000,'','VND'),
  mk('H02','S4A','0L','VN10','000101','002','2026-10-10','C01','SIGNED',-200000,'','VND'),
  mk('H03','S4A','0L','VN10','000102','001','2026-10-31','C99','SIGNED',0,'','VND'),
  mk('H04','S4A','0L','TH10','000201','001','2026-10-20','C03','SIGNED',12345,'','USD'),
  mk('H05','S4A','0L','TH10','000202','001','2026-10-21','C03','SIGNED',-345,'','USD','000201/001'),
  mk('C01','S4A','0L','VN10','000301','001','2026-11-03','C02','ABS_DC',500000,'D','VND'),
  mk('C02','S4A','0L','VN10','000302','001','2026-11-10','C02','ABS_DC',100000,'C','VND'),
  mk('C03','S4A','0L','VN10','000303','001','2026-11-15','C04','ABS_DC',200000,'D','VND'),
  mk('C04','S4A','0L','TH10','000401','001','2026-11-08','C03','SIGNED',2500,'','USD'),
  mk('C05','S4A','0L','TH10','000402','001','2026-11-28','C04','SIGNED',0,'','USD'),
  mk('C06','S4A','0L','VN10','000304','001','2026-11-30','C02','ABS_DC',50000,'D','VND'),
  mk('C07','S4B','0L','VN10','000301','001','2026-11-03','C02','SIGNED',300000,'','VND'),
  mk('X01','S4A','2L','VN10','000801','001','2026-11-03','C01','SIGNED',900000,'','VND'),
  mk('X02','S4A','0L','VN10','000901','001','2026-12-01','C01','SIGNED',700000,'','VND')
];
const master = [
  ['S4A','100','VN10','C01','NORTH'],
  ['S4A','100','VN10','C02','SOUTH'],
  ['S4A','100','VN10','C04','NORTH'],
  ['S4B','100','VN10','C02','CENTRAL'],
  ['S4A','100','TH10','C03','EXPORT'],
  ['S4A','100','TH10','C04','EXPORT']
].map(([system,client,company,customer,region])=>({system,client,company,customer,region}));
const inScope = r => ['S4A','S4B'].includes(r.system) && r.client==='100' &&
  r.ledger==='0L' && ['VN10','TH10'].includes(r.company) && r.year==='2026' &&
  r.date>='2026-10-01' && r.date<'2026-12-01';
function normalize(r) {
  assert(keyCols.every(c=>validText(r[c])),'INVALID_KEY');
  assert(/^2026-\d{2}-\d{2}$/.test(r.date),'DATE_SHAPE');
  assert(Number.isSafeInteger(r.raw),'INVALID_AMOUNT');
  assert(['VND','USD'].includes(r.currency),'INVALID_CURRENCY');
  let signedMinor;
  if(r.mode==='SIGNED') signedMinor=r.raw;
  else {
    assert(r.mode==='ABS_DC' && r.raw>=0 && ['D','C'].includes(r.dc),'SIGN_CONTRACT');
    signedMinor=r.dc==='C' ? -r.raw : r.raw;
  }
  return {...r,signedMinor,sourceRow:r.id,cut:'C17',rule:'RULE_SIGN02_V1'};
}
const selected = raw.filter(inScope).map(normalize);
const hist = selected.filter(r=>r.date<'2026-11-01');
const current = selected.filter(r=>r.date>='2026-11-01');
const totals = rows => ({
  VND:rows.filter(r=>r.currency==='VND').reduce((s,r)=>s+r.signedMinor,0),
  USD:rows.filter(r=>r.currency==='USD').reduce((s,r)=>s+r.signedMinor,0)
});
function index(rows) {
  const m=new Map();
  for(const r of rows) {const k=key(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r);}
  return m;
}
function compare(actual,expected,cols=payloadCols) {
  const a=index(actual), e=index(expected);
  assert([...e.values()].every(v=>v.length===1),'EXPECTED_NOT_UNIQUE');
  const missing=[...e.keys()].filter(k=>!a.has(k)).length;
  const extra=[...a.keys()].filter(k=>!e.has(k)).length;
  const copies=[...a.values()].reduce((s,v)=>s+v.length-1,0);
  const changed=[...e].filter(([k,v])=>a.has(k)&&a.get(k).length===1&&
    cols.some(c=>a.get(k)[0][c]!==v[0][c])).length;
  return {rows:actual.length,keys:a.size,missing,extra,copies,changed,totals:totals(actual)};
}
function enrich(facts,md,{omitSystem=false,inner=false,strict=true}={}) {
  const fields=omitSystem?['client','company','customer']:['system','client','company','customer'];
  const mkey=r=>JSON.stringify(fields.map(c=>r[c]));
  if(strict) {
    const seen=new Set();
    for(const m of md) {
      assert(fields.every(c=>validText(m[c]))&&validText(m.region),'MASTER_INVALID');
      assert(!seen.has(mkey(m)),'MASTER_DUPLICATE');seen.add(mkey(m));
    }
  }
  return facts.flatMap(f=>{
    const matches=md.filter(m=>fields.every(c=>f[c]!==null&&f[c]===m[c]));
    if(!matches.length) return inner?[]:[{...f,region:'UNASSIGNED',quality:'NO_MASTER'}];
    return matches.map(m=>({...f,region:m.region,quality:'MATCHED'}));
  });
}
function group(rows,withRegion=true) {
  const m=new Map();
  for(const r of rows) {
    const values=withRegion?[r.company,r.currency,r.region]:[r.company,r.currency];
    const k=JSON.stringify(values);
    if(!m.has(k))m.set(k,{key:values,net:0,sourceRows:0});
    const g=m.get(k);g.net+=r.signedMinor;g.sourceRows++;
  }
  return [...m.values()].sort((a,b)=>JSON.stringify(a.key).localeCompare(JSON.stringify(b.key)));
}
// Independent signed values and expected enrichment, not copied from actual output.
const expectedAmounts={H01:1000000,H02:-200000,H03:0,H04:12345,H05:-345,
  C01:500000,C02:-100000,C03:200000,C04:2500,C05:0,C06:50000,C07:300000};
const expectedRegions={H01:'NORTH',H02:'NORTH',H03:'UNASSIGNED',H04:'EXPORT',H05:'EXPORT',
  C01:'SOUTH',C02:'SOUTH',C03:'NORTH',C04:'EXPORT',C05:'EXPORT',C06:'SOUTH',C07:'CENTRAL'};
const expected=raw.filter(r=>Object.hasOwn(expectedAmounts,r.id)).map(r=>({...r,
  signedMinor:expectedAmounts[r.id],region:expectedRegions[r.id],
  quality:r.id==='H03'?'NO_MASTER':'MATCHED'}));
const fullCols=[...payloadCols,'region','quality'];
const baseline=enrich([...hist,...current],master);
const compact=r=>[r.rows,r.keys,r.missing,r.extra,r.copies,r.changed,r.totals.VND,r.totals.USD];
const cases={A:compare(baseline,expected,fullCols)};
assert(raw.length===14&&selected.length===12&&hist.length===5&&current.length===7,'COUNTS');
eq(totals(hist),{VND:800000,USD:12000},'H_TOTAL');
eq(totals(current),{VND:950000,USD:2500},'N_TOTAL');
eq(compact(cases.A),[12,12,0,0,0,0,1750000,14500],'A');
assert(baseline.filter(r=>r.quality==='MATCHED').length===11,'MATCH_COUNT');
assert(baseline.filter(r=>r.signedMinor===0).length===2,'ZERO_COUNT');
const expectedGroups=[
  {key:['TH10','USD','EXPORT'],net:14500,sourceRows:4},
  {key:['VN10','VND','CENTRAL'],net:300000,sourceRows:1},
  {key:['VN10','VND','NORTH'],net:1000000,sourceRows:3},
  {key:['VN10','VND','SOUTH'],net:450000,sourceRows:3},
  {key:['VN10','VND','UNASSIGNED'],net:0,sourceRows:1}
].sort((a,b)=>JSON.stringify(a.key).localeCompare(JSON.stringify(b.key)));
eq(group(baseline),expectedGroups,'QUERY_GROUPS');
eq(group(baseline,false),[
  {key:['TH10','USD'],net:14500,sourceRows:4},
  {key:['VN10','VND'],net:1750000,sourceRows:8}
],'QUERY_COMPANY');
cases.B=compare(enrich([...hist,...current.filter(r=>r.id!=='C06')],master),expected,fullCols);
eq(compact(cases.B),[11,11,1,0,0,0,1700000,14500],'B_STALE_ACTIVE');
cases.C=compare(enrich([...hist,...current,clone(hist.find(r=>r.id==='H03'))],master),expected,fullCols);
eq(compact(cases.C),[13,12,0,0,1,0,1750000,14500],'C_OVERLAP_ZERO');
cases.D=compare(baseline.filter(r=>r.id!=='H03'),expected,fullCols);
eq(compact(cases.D),[11,11,1,0,0,0,1750000,14500],'D_GAP_ZERO');
const wrongSign=clone(baseline);wrongSign.find(r=>r.id==='C02').signedMinor=100000;
cases.E=compare(wrongSign,expected,fullCols);
eq(compact(cases.E),[12,12,0,0,0,1,1950000,14500],'E_SIGN');
const fanout=enrich([...hist,...current],master,{omitSystem:true,strict:false});
cases.F=compare(fanout,expected,fullCols);
eq(compact(cases.F),[16,12,0,0,4,0,2500000,14500],'F_FANOUT');
// changed only counts keys with one actual row; F must fail copies even if changed=0.
cases.G=compare(enrich([...hist,...current],master,{inner:true}),expected,fullCols);
eq(compact(cases.G),[11,11,1,0,0,0,1750000,14500],'G_INNER');
const november=baseline.filter(r=>r.date>='2026-11-01');
cases.H=compare(november,expected,fullCols);
eq(compact(cases.H),[7,7,5,0,0,0,950000,2500],'H_DIFFERENT_SCOPE');
const newValid={...clone(baseline.find(r=>r.id==='C01')),id:'C08',document:'000305',sourceRow:'C08'};
const expanded=[...baseline,newValid];
assert(index(expanded).size===13,'I_VALID_NEW_KEY');
eq(totals(expanded),{VND:2250000,USD:14500},'I_NEW_EXPECTED');
cases.I=compare(expanded,expected,fullCols);
eq(compact(cases.I),[13,13,0,1,0,0,2250000,14500],'I_OLD_SCOPE_COMPARISON');
const compensated=clone(baseline);
compensated.find(r=>r.id==='C01').signedMinor+=10000;
compensated.find(r=>r.id==='C02').signedMinor-=10000;
cases.J=compare(compensated,expected,fullCols);
eq(compact(cases.J),[12,12,0,0,0,2,1750000,14500],'J_COMPENSATING');
eq(group(compensated),expectedGroups,'J_GROUPS_STILL_EQUAL');
const shortened=new Map();
for(const r of baseline)shortened.set(JSON.stringify(keyCols.filter(c=>c!=='system').map(c=>r[c])),r);
cases.K=compare([...shortened.values()],expected,fullCols);
eq(compact(cases.K),[11,11,1,0,0,0,1250000,14500],'K_KEY_COLLAPSE');
const suppressed=group(baseline).filter(g=>g.net!==0);
assert(suppressed.length===4&&suppressed.reduce((s,g)=>s+g.sourceRows,0)===11,'L_SUPPRESSION');
const wrongRegion=clone(baseline);wrongRegion.find(r=>r.id==='C07').region='SOUTH';
cases.M=compare(wrongRegion,expected,fullCols);
eq(compact(cases.M),[12,12,0,0,0,1,1750000,14500],'M_MAPPING');
assert(JSON.stringify(group(wrongRegion))!==JSON.stringify(expectedGroups),'M_BUCKETS');
function rejects(fn,label){let caught=false;try{fn();}catch{caught=true;}assert(caught,label);}
rejects(()=>normalize({...raw[5],dc:'?'}),'BAD_DC_REJECTED');
rejects(()=>normalize({...raw[0],document:null}),'NULL_KEY_REJECTED');
rejects(()=>normalize({...raw[0],raw:null}),'NULL_AMOUNT_REJECTED');
rejects(()=>normalize({...raw[0],currency:'?'}),'BAD_CURRENCY_REJECTED');
rejects(()=>enrich(selected,[...master,clone(master[0])]),'DUP_MASTER_REJECTED');
rejects(()=>compare(baseline,[...expected,clone(expected[0])],fullCols),'DUP_EXPECTED_REJECTED');
eq(group([...baseline].reverse()),expectedGroups,'ROW_ORDER_NOT_BUSINESS_ORDER');
assert(baseline.find(r=>r.id==='H05').ref==='000201/001','REVERSAL_REF');
for(const [name,result] of Object.entries(cases))console.log(name,compact(result));
console.log('L: groups4 / SourceRows11; persistence detail remains12');
console.log('ALL_SYNTHETIC_FLOW_ASSERTIONS_PASSED');
```

### 7.1 Ma trận tự đối chiếu

Các ca độc lập, không áp B rồi tiếp C/D lên kết quả B. Chuẩn chung A là expected C17; I là biến thể hợp lệ cần chuẩn mở rộng riêng, không được lén sửa chuẩn cũ.

| Ca | Quan sát tổng hợp | Dòng/key | Thiếu key | Bản sao dư | Key sai payload duy nhất | VND minor | USD minor |
|---|---|---:|---:|---:|---:|---:|---:|
| A | H17/N17/M17 đúng | 12/12 | 0 | 0 | 0 | 1750000 | 14500 |
| B | N17 active chưa có C06 | 11/11 | 1 | 0 | 0 | 1700000 | 14500 |
| C | H03 chồng hai branch | 13/12 | 0 | 1 | 0 | 1750000 | 14500 |
| D | H03 lọt khoảng hở | 11/11 | 1 | 0 | 0 | 1750000 | 14500 |
| E | C02 sai dấu | 12/12 | 0 | 0 | 1 | 1950000 | 14500 |
| F | Predicate master bỏ System | 16/12 | 0 | 4 | 0 theo quy ước so key duy nhất | 2500000 | 14500 |
| G | Inner join loại C99 | 11/11 | 1 | 0 | 0 | 1750000 | 14500 |
| H | Chỉ tháng 11 so nhầm chuẩn hai tháng | 7/7 | 5 theo chuẩn C17 | 0 | 0 | 950000 | 2500 |
| I | Thêm C08 hợp lệ, dùng nhầm chuẩn cũ | 13/13 | 0, thừa 1 so C17 | 0 | 0 | 2250000 | 14500 |
| J | C01/C02 sai bù trừ | 12/12 | 0 | 0 | 2 | 1750000 | 14500 |
| K | Dùng key rút gọn và giữ bản cuối | 11/11 | 1 | 0 | 0 | 1250000 | 14500 |
| M | C07 bị gán SOUTH | 12/12 | 0 | 0 | 1 | 1750000 | 14500 |

Ca L thuộc lớp hiển thị: suppression bỏ nhóm UNASSIGNED nên còn bốn group/SourceRows11, trong khi detail và persistence giả định vẫn 12 dòng. Không đặt L vào cùng cột “dòng fact” rồi kết luận mất một record ở aDSO.

`changed=0` của F không nói payload đã đúng: hàm chỉ so payload trên key có đúng một occurrence thực tế. Khi copies>0 phải giữ FAIL multiplicity trước; không cho chỉ số changed che lỗi hoặc chọn một occurrence tùy ý. Oracle không phải thư viện reconciliation phổ quát; tập lớn, kiểu dữ liệu khác hoặc schema mới cần thiết kế cổng riêng.

### 7.2 Vì sao oracle có thể đồng ý mà hệ thống vẫn chưa được nghiệm thu

- Oracle lấy cùng rule đã viết, không thực thi mapping hoặc Query SAP thực.
- H17/N17 là mảng được cung cấp, không kiểm durability, activation hay lỗi nạp một phần thật.
- Scope và audience là hợp đồng tổng hợp; không có session identity hoặc analysis authorization được xác thực.
- Code không kiểm mọi calendar date; regex chỉ kiểm hình dạng ngày và dữ liệu cố định của fixture đã được kiểm bảng. Parser sản xuất cần điều kiện ngày hợp lệ tương ứng.
- Không mô phỏng source record modes hoặc change log của một extractor thật. Dấu SignedMinor và quy tắc ABS_DC của lab không thay thế tài liệu delta của source.
- Không có đo thời gian Query, tải HANA, cache hoặc concurrency. Mã in nhanh không phải benchmark BW.

Muốn dùng kết quả cho một hệ thống được phép, phải có readback của đúng điểm thực tế, đối chiếu nguồn độc lập cùng cut và người chịu trách nhiệm xác nhận. Không có quyền hoặc thiếu bằng chứng thì giữ HOLD/UNKNOWN, không chuyển sang đọc bảng nội bộ để né giới hạn.

## 8. Sản phẩm mẫu: hồ sơ theo một ô Query về chứng từ

### 8.1 Đầu vào, quyết định và đầu ra

**Đầu vào:** hợp đồng mục 3, bảng nguồn/master mục 4, hai active image H17/N17 và định nghĩa logic DEF_FLOW02_V1. **Đầu ra cần bàn giao:** sơ đồ có chú giải, inventory, ledger cạnh, control table, danh sách ngoại lệ và biên bản có giới hạn. Bộ sản phẩm đủ để một người khác chọn ô `VN10/VND/SOUTH`, tìm đúng C01/C02/C06 và tự tính `500000 − 100000 + 50000 = 450000`.

Không đi từ ô SOUTH để tìm một con số bất kỳ cùng 450000 rồi coi đó là lineage. Phải có quan hệ đóng góp cụ thể theo key; nếu hai payload bị sửa bù trừ như J, ô đó vẫn là 450000 nhưng chi tiết sai.

| Quyết định thiết kế | Lý do | Phản ví dụ nếu bỏ qua |
|---|---|---|
| Ghi cả transformation và DTP trên cạnh nạp | Rule và selection có thể sai độc lập | Sửa dấu đúng nhưng vẫn chọn nhầm 2L |
| Tách H17/N17 bằng khoảng rõ, giữ full key | Union cần phủ đủ và không nhân cùng giao dịch | H03=0 bị lặp hoặc thiếu nhưng net không đổi |
| Ghi reporting-visible readback riêng với record nhận | Thành công tiếp nhận không chứng minh điểm báo cáo đã thấy ảnh mới | Ca B thiếu C06 tại active image |
| Giữ provider là lớp ảo và Query là phép phân tích | Tránh tìm một request không tồn tại của CPL_NET02 | Chạy lại load để chữa lỗi Query hoặc join |
| Dùng master namespace và giữ ngoại lệ | Cùng customer code ở hai system khác Region | Ca F fan-out, ca G mất H03 |
| So key/payload trước grand total | Các sai lệch có thể bù trừ trong cùng nhóm | J và M sai dù tổng tiền đúng |

**Nhánh ngoại lệ:** Khi H03 thiếu master, bảo toàn fact và ghi riêng HOLD chất lượng phân vùng. Khi request/active cut không nối được, ghi UNKNOWN/HOLD dữ liệu chưa chứng nhận. Khi Query chỉ có một ảnh Top-N hay suppression chưa rõ, ghi coverage chưa xác minh; không tự công bố toàn bộ sản phẩm từ ảnh mẫu.

### 8.2 Biên bản tổng hợp có thể tái lập

```text
Artifact: LAB_FLOW02 / DESIGN_AND_IN_MEMORY_ONLY
Definition: DEF_FLOW02_V1
Source: SRC_SALES_C17 ; dataCut 2026-12-01T02:00:00Z
Scope: S4A,S4B / client100 / ledger0L / VN10,TH10 / posting[2026-10-01,2026-12-01)
Key: System,Client,Ledger,Company,FiscalYear,Document,Item
Rules: RULE_SIGN02_V1 ; MAP_REGION02_V1
Required images: H17 + N17 + CUST_M17, all linked to C17
L_H: 5 keys ; VND800000 / USD12000 minor
L_C: 7 keys ; VND950000 / USD2500 minor
U02: 12 rows / 12 keys ; missing0 / extra0 / copies0 / changed0
J02: 12 rows ; MATCHED11 / NO_MASTER1 ; H03 kept at amount0
Query V1: 5 groups ; SUM(SourceRows)=12
Query V2: 2 groups ; VN10/VND1750000 rows8 ; TH10/USD14500 rows4
Drill sample SOUTH: C01 500000 + C02 -100000 + C06 50000 =450000 VND minor
Data preservation: PASS for supplied fixture only
Region completeness: HOLD H03 / C99, owner master-data team in scenario
SAP runtime and actual audience: NOT_EXECUTED / UNVERIFIED
Release in a real system: HOLD pending authorized evidence and owner decision
```

Người đọc không được thay các dòng `NOT_EXECUTED` bằng Completed vì sơ đồ hoặc oracle đẹp. Hồ sơ thực còn cần liên kết đúng bản object, nguồn/reference có thể đọc lại, native run/request được phép và lần đọc Query. Cần ghi ai xác nhận, thời điểm quan sát và phạm vi được phép chia sẻ; không chèn mật khẩu, token, dữ liệu thật hoặc URL quản trị nhạy cảm vào tài liệu học.

### 8.3 Khi nào một cạnh trên sơ đồ được xem là đã giải thích đủ?

Một cạnh đạt trong lab khi người kiểm trả lời được:

- Input/output có cùng hợp đồng và cut liên quan, không chỉ cùng tên.
- Quy tắc làm đổi số dòng, số key hoặc giá trị được viết rõ, có expected độc lập.
- Nếu đổi grain, có cách hồi về đóng góp nguồn không cộng trùng.
- Sai lệch được gắn với điểm đầu tiên không khớp, không kết luận nguyên nhân vượt bằng chứng.
- Kết quả dữ liệu, chất lượng, quyền và runtime được ghi riêng.

Ca A có thể PASS bảo toàn dữ liệu nhưng H03 vẫn thiếu thuộc tính. Đây không phải mâu thuẫn: hai cổng trả lời hai câu hỏi khác nhau. Một sản phẩm yêu cầu mọi fact phải có Region xác định vẫn phải giữ HOLD cho đến khi ngoại lệ được giải quyết theo chính sách được duyệt và ảnh master mới có expected riêng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể | Cách sửa trong hồ sơ |
|---|---|---|
| Chỉ ghi nguồn → aDSO → Query | Bỏ mất rule, selection và lớp provider | Thêm mã cạnh, source/target, TR/DTP và R_Q |
| Ghi DataSource là nơi lưu 14 dòng | Nhầm metadata/pass-through với persistence | Gọi 14 là source handoff, chỉ ra điểm chứng minh count |
| Vẽ DTP nạp vào CompositeProvider như bảng | Nhầm đường đọc với đường lưu | Gắn R_H/R_C và node virtual; extraction riêng phải kiểm riêng |
| Chỉ ghi “aDSO active” | Không biết định nghĩa hay request, điểm báo cáo nào | Ghi loại/settings, trạng thái dữ liệu và readback cụ thể |
| Cộng inbound+active+change log | Đếm nhiều biểu diễn của cùng giao dịch | Chọn đúng giao diện/điểm đọc theo hợp đồng và release |
| Dùng Document/Item làm key chung | Gộp C01 với C07 khác system | Giữ đủ namespace trước khi union hoặc persist |
| Cho union tự xử lý chồng nhánh | Ca C vẫn sai grain dù net đúng | So key intersection và multiplicity từng branch |
| Chọn master theo mã customer trần | Fan-out hoặc gán sai Region | Map đủ namespace và kiểm target duy nhất |
| Inner join để bỏ NO_MASTER | H03 mất mà tổng vẫn đúng | Giữ fact theo hợp đồng; chất lượng có cổng riêng |
| Tin tổng và count nhóm | J sai hai amount vẫn không đổi ô SOUTH | So payload theo key trước aggregation |
| So Query tháng 11 với source hai tháng | Quy sai scope thành thiếu dữ liệu | Chốt biến/filter hiệu lực và expected đúng manifest |
| Lấy ảnh báo cáo làm chứng nhận runtime | Có thể sai cut, audience hoặc coverage | Giữ bản đồ chạy và bằng chứng đọc thật riêng |

Không gỡ một lỗi bằng cách nới hợp đồng sau khi nhìn kết quả. Nếu yêu cầu nghiệp vụ thay đổi hợp lệ, lập version mới và giữ lịch sử kết luận cũ. Ví dụ I có thêm giao dịch hợp lệ cùng amount 500000, không được khử vì giống tiền C01; cần expected mới 13 key và VND2250000.

## Bài thực hành

Các bài độc lập, chỉ dùng dữ kiện tổng hợp. Hãy tự tính hoặc chạy oracle trong bộ nhớ trước khi mở phần tự đối chiếu. Không có bài nào yêu cầu thao tác tenant SAP, chạy DTP hoặc xin rộng quyền để hoàn thành.

### Bài 1. Hoàn thiện ba góc nhìn

**Đầu vào:** bản sơ đồ chỉ ghi `DS_C02 → ZL_CUR02 → CPL_NET02 → QL_NET02`. Người giao ghi “có 7 record” nhưng không nói điểm đọc; H17 có 5 key theo hợp đồng.

**Đầu ra:** Bổ sung loại mỗi hộp, loại mỗi cạnh và ít nhất bốn thông tin phải hỏi từ hồ sơ được phép trước khi kết luận Query có đủ C17. Viết một câu phân biệt “DTP nhận 7” với “N17 active nhìn thấy 7”. Không bịa request ID hoặc khẳng định nguyên nhân activation.

### Bài 2. Ngày biên bằng 0

**Đầu vào:** Ca C đưa H03 vào cả hai branch; ca D bỏ H03 khỏi cả hai. Các dòng khác giống A. Hai ca độc lập.

**Đầu ra:** Tính dòng/key, số bản sao dư hoặc key thiếu, hai tổng tiền. Nêu một phép kiểm trước union và một phép kiểm sau union có thể bắt lỗi. Giải thích vì sao không sửa bằng việc chỉ so net hoặc xóa tất cả các dòng amount0.

### Bài 3. Chọn đúng cạnh điều tra

**Đầu vào:** Bộ quan sát B cho thấy active N17 thiếu C06; H17 đúng. Một quan sát F khác có active H17/N17 đủ nhưng sau join có 16 dòng.

**Đầu ra:** Với B, tính provider count và tổng tiền; nêu bằng chứng cần bổ sung trước khi khẳng định nguyên nhân. Với F, tính tăng VND và số bản sao dư; chỉ ra cạnh đầu tiên phải kiểm và predicate nào bị thiếu. Không đề xuất chạy nạp lại để chữa join.

### Bài 4. Query đúng một ô vẫn có thể sai

**Đầu vào:** Ca J tăng C01 10000 và giảm C02 10000. Ca M riêng biệt gán C07 sang SOUTH thay vì CENTRAL. Query V1 có group key Company/Currency/Region.

**Đầu ra:** Tính số key sai payload, tổng VN10/VND và SOUTH trong mỗi ca. Chỉ ra trường hợp mà cả group key lẫn group totals vẫn khớp, và cổng nào còn bắt được. Nêu điều kiện kiểm khác nếu người kiểm chỉ được phép nhìn một output aggregate thay vì chi tiết.

### Bài 5. Không gộp giao dịch hợp lệ

**Đầu vào:** Tạo C08 giống C01 về payload, nhưng Document=`000305`, Item=`001`; đây là giao dịch hợp lệ mới trong cùng phạm vi ngày. So sánh thêm một biến thể khác giữ bản cuối theo key không có System trên baseline A.

**Đầu ra:** Tính count/key/tổng của ảnh có C08; viết version expected phù hợp thay vì sửa C17. Với biến thể key rút gọn, chỉ ra hai key đụng nhau, key đầy đủ bị mất và VND còn lại. Phân biệt quy tắc demo Map trong code với cơ chế update aDSO thật chưa kiểm.

### Bài 6. Bàn giao một kết luận có giới hạn

**Đầu vào:** Ca A đạt oracle. Query V1 chỉ có ảnh bốn nhóm, không rõ zero suppression; chưa có native request/activation evidence, runtime definition hoặc audience thực. H03 vẫn NO_MASTER. Có người muốn ghi “BW đã đúng, được công bố”.

**Đầu ra:** Viết biên bản ngắn tách bảo toàn fixture, coverage màn hình, chất lượng Region và runtime. Nêu ba nhóm bằng chứng cần bổ sung từ người có quyền. Kèm đường truy vết ô SOUTH về ba chứng từ và phép tính 450000; không đưa dữ liệu ra audience khác hoặc tự mở thêm quyền.

<details>
<summary>Gợi ý tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** DS_C02 là metadata/pass-through; ZL_CUR02 là persistence theo Standard/Write Change Log của lab; CPL_NET02 virtual; QL_NET02 analytic definition. Cạnh vào ZL_CUR02 cần TR_C02/DTP_C02, selection, rule dấu và điểm đọc; hai cạnh sau là đọc/provider assignment và Query context. Cần ít nhất definition version, manifest/cut của N17, trạng thái/request và active readback, plus filter/biến/audience Query hoặc master M17. “Nhận 7” là record xử lý ở một bước được nêu; “active thấy 7” là tập đọc phục vụ báo cáo sau các điều kiện tương ứng. Chưa có bằng chứng thì UNKNOWN, không tự gán lỗi activation.

**Bài 2.** C có 13 dòng/12 key, một bản sao dư; D có 11 dòng/11 key, thiếu H03. Cả hai VND1750000/USD14500 minor. Trước union kiểm khoảng ngày và key giao hai nhánh; sau union kiểm full key/multiplicity/coverage với expected. H03=0 vẫn là một chứng từ cần giữ. Xóa mọi dòng 0 sẽ còn làm mất C05 hợp lệ và không chữa thiết kế partition.

**Bài 3.** B có 11 key, VND1700000/USD14500. Nối source N17, đúng request/definition, trạng thái dữ liệu, thời điểm và điểm đọc được hỗ trợ; chưa kết luận nguyên nhân chỉ từ dòng thiếu. F có 16 dòng/12 key, bốn bản sao dư; VND2500000, tăng750000; USD14500. Bốn fact C01/C02/C06/C07 bị nhân khi bỏ System khỏi master predicate; số cộng thêm là 500000−100000+50000+300000=750000. Kiểm R_M/R_U tại J02, không sửa Query để chia tổng hoặc chạy lại DTP.

**Bài 4.** J có hai key sai amount, VN10/VND1750000 và SOUTH450000 không đổi; mọi group key và totals của V1 vẫn khớp. So payload C01/C02 với nguồn độc lập bắt lỗi. M có một key sai Region; grand total VN10/VND1750000 không đổi, SOUTH750000 và CENTRAL biến mất, nên group comparison đã bắt được. Nếu chỉ được phép nhìn aggregate, không thể chứng minh toàn bộ payload chi tiết; ghi giới hạn và nhờ người có quyền thực hiện cổng kiểm cần thiết, không tự mở phạm vi.

**Bài 5.** Ảnh mở rộng có13 key, VND2250000/USD14500; giữ C01 và C08 riêng. Có thể gọi manifest C18-LAB với expected/rule rõ và không đổi lịch sử C17. Ở key rút gọn, C01/S4A và C07/S4B va nhau; vì demo đưa C07 sau, C01 bị mất, còn11 key/VND1250000/USD14500. Đó là hành vi Map của phản ví dụ, không chứng nhận aDSO thực overwrite tương tự khi thay key.

**Bài 6.** Data preservation PASS chỉ cho fixture A:12 key và totals đã chốt. Coverage ảnh bốn nhóm UNKNOWN so V1 năm nhóm; có thể do suppression nhưng chưa xác minh. Region completeness HOLD tại H03/C99. SAP runtime/audience NOT_EXECUTED hoặc UNVERIFIED; release HOLD. Cần nguồn/reference cùng cut và readback chi tiết hợp lệ; object/version/request và activation/reporting-visible evidence; Query filter/biến/coverage/audience và người xác nhận. SOUTH liên quan C01/000301/001 +500000, C02/000302/001 −100000 và C06/000304/001 +50000 trong namespace S4A/100/0L/VN10/2026, cộng450000 minor VND. Không đưa H03 sang NORTH để làm mất ngoại lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao DataSource được gọi là điểm vào nhưng không được gắn nhãn “PERSIST: 14 dòng” trong sơ đồ này?
2. Khi aDSO có định nghĩa active, điều gì còn thiếu để kết luận ảnh C17 đã phục vụ báo cáo của loại Standard có Write Change Log trong lab?
3. Vì sao tách transformation khỏi DTP giúp phân biệt lỗi chuẩn hóa dấu với lỗi phạm vi ngày?
4. Nếu mọi master key là duy nhất, left join có tự chứng minh mọi fact đã có Region xác định không? Cần kiểm thêm điều kiện nào?
5. Một Query giảm từ năm nhóm xuống hai nhóm mà tổng từng currency không đổi có thể là thiết kế hợp lệ khi nào? Điều kiện nào không được âm thầm đổi?
6. Một nhóm bằng 0 biến mất khỏi màn hình cho phép kết luận fact gốc đã mất khỏi aDSO hay chưa? Vì sao?
7. Oracle tổng hợp chạy PASS cho phép ký xác nhận analysis authorization hoặc thời gian đáp ứng của SAP thật hay không? Kết luận phù hợp là gì?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** DataSource mô tả field được chuyển từ nguồn, không lưu dataset; 14 dòng thuộc source handoff của fixture. Gắn persistence vào DataSource sẽ khiến người kiểm tìm sai điểm lưu và nhầm metadata với bằng chứng có dữ liệu.

**Câu 2.** Cần liên kết đúng request/data cut C17 và bằng chứng dữ liệu đã được activate, rồi readback đúng điểm reporting-visible. Activation định nghĩa chỉ chứng minh object sẵn sàng theo trạng thái được quan sát, không chứng minh request dữ liệu đã hoàn tất; quy tắc đọc còn phụ thuộc loại/settings.

**Câu 3.** Transformation quyết định payload đích; DTP quyết định cách/tập được chuyển. Vì vậy C02 bị đổi dấu sai cần kiểm rule dấu, còn X01 ledger2L hoặc X02 ngoài tháng lọt vào cần kiểm selection cùng source contract, không sửa một lớp để bù lỗi lớp kia.

**Câu 4.** Không. Uniqueness ngăn một fact bị nhân bởi nhiều master match nhưng không bảo đảm tồn tại match. Phải kiểm coverage, null/NO_MASTER và policy ngoại lệ; H03/C99 được giữ với UNASSIGNED nhưng cổng chất lượng vẫn HOLD.

**Câu 5.** Hợp lệ khi bỏ Region khỏi group key như V1 sang V2, cùng tập fact và phép cộng đúng: hai nhóm đại diện đủ 12 đóng góp. Scope, cut, audience, currency/scale và rule đo không được đổi ngầm; nếu đổi thì phải có expected và kết luận mới tương ứng.

**Câu 6.** Chưa. Zero suppression, layout hoặc filter hiệu lực có thể làm mất nhóm hiển thị mà không xóa dữ liệu persistence. Cần tách kiểm coverage màn hình/Query khỏi kiểm full-key detail tại điểm được phép; không xóa H03/C05 vì amount0.

**Câu 7.** Không. Oracle chỉ chứng minh lập luận và các assertion trên hằng số tổng hợp, không có session identity, authorization engine, tải HANA hay thời gian Query thật. Ghi fixture PASS riêng, runtime/audience UNVERIFIED hoặc NOT_EXECUTED và giữ release HOLD đến khi có bằng chứng được phép.

</details>

## Checklist nghiệm thu

- [ ] Mỗi object/node đã ghi đúng vai trò; DataSource/TR/DTP không bị nhầm thành kho, U02/J02 không bị nhầm thành bảng có request.
- [ ] Cạnh nạp ghi source/target, TR/DTP, rule dấu và selection; cạnh đọc ghi provider assignment, mapping/filter và điểm đọc tương ứng.
- [ ] Loại/settings Standard có Write Change Log được ghi rõ; activation định nghĩa và activation dữ liệu không bị đánh đồng.
- [ ] H17/N17/M17 gắn cùng C17, đúng ngày biên và data cut; chưa có readback thật thì ghi UNKNOWN, không suy từ tên object.
- [ ] Key đủ bảy thành phần và payload/đơn vị đã chốt; C01/S4A không bị gộp với C07/S4B, VND không cộng với USD.
- [ ] Hai branch phủ đúng 12 key, không overlap/gap; kiểm cả H03=0 để tổng tiền không che mất hoặc lặp fact.
- [ ] Master được kiểm uniqueness lẫn coverage theo System/Client/Company/Customer; H03 giữ fact và ghi HOLD chất lượng riêng.
- [ ] Đối chiếu từng cạnh có count, distinct key, missing/extra/copies và payload; ca J vẫn FAIL dù tổng và nhóm đều khớp.
- [ ] Query V1/V2 có group key, filter, audience và coverage rõ; SourceRows hồi đúng 12 và suppression không bị hiểu là xóa persistence.
- [ ] Ô SOUTH truy được về đúng ba key C01/C02/C06, phép tính 500000−100000+50000=450000 minor VND và provenance của từng dòng.
- [ ] Biên bản tách bảo toàn fixture PASS, chất lượng Region HOLD và runtime/audience chưa xác minh; không công bố SAP đã đúng từ oracle.
- [ ] Hồ sơ bàn giao có version đồ thị/rule, ngoại lệ và chủ thể xử lý; chỉ dùng dữ liệu tổng hợp, không kết nối/cấu hình/nạp/deploy hoặc mở rộng quyền.

## 9. Giữ sơ đồ hữu dụng khi mô hình thay đổi

Một sơ đồ là tài liệu sống theo định nghĩa và các phạm vi đã được chứng minh, không phải ảnh đẹp lưu một lần. Khi nguồn, DTP selection, aDSO key/settings, provider mapping, master policy hay Query variables đổi, xác định chính xác cạnh nào phải kiểm lại. Không mặc định thay provider dưới cùng technical name là không ảnh hưởng phía trên.

Với LAB_FLOW02, việc đổi tháng báo cáo không chỉ thay tiêu đề. Nó có thể đổi ranh giới H/N, expected nguồn, master snapshot, tập được audience nhìn thấy và Query group. Một thay đổi Region cũng có thể không đổi grand total nhưng thay câu trả lời kinh doanh. Vì vậy cần giữ cả version đồ thị, version rule, data cut và biên bản từng lần quan sát.

Giá trị cuối cùng của sơ đồ là khả năng nói chính xác: **số nào, từ những khóa nào, qua quy tắc nào, tại điểm đọc nào, trong phạm vi quyền nào**. Những phần chưa có bằng chứng vẫn được ghi rõ. Oracle của bài giúp kiểm lập luận và số học; bằng chứng vận hành thật phải được thu thập riêng theo quyền và quy trình được duyệt.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu ngày **17/12/2026**. Tài liệu product/version phải được kiểm lại khi áp dụng trên landscape thật. Mọi object ZL/DS/TR/DTP/CPL/QL, manifest, dữ liệu, metric SourceRows và quy tắc quyết định trong LAB_FLOW02 là thiết kế học tập, không phải Business Content hay log SAP có sẵn.

1. [SAP Learning — Outlining the Data Flow](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/outlining-the-data-flow_e7ca1018-af16-4f69-ba13-ca8e5f420f65): các object và đường nguồn tới Query, DataSource không lưu dữ liệu.
2. [SAP Help — Creating a Data Flow Object](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/0d4e35ac340c42d790aa3188bd4641a1.html?locale=en-US&state=PRODUCTION&version=latest): mô tả kịch bản, object và quan hệ trong data flow object.
3. [SAP Learning — Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): mapping transformation và vai trò selection/transfer của DTP.
4. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key, active/inbound/change log và reporting của loại standard trong bài.
5. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): khác biệt modeling properties và giao diện truy cập được hỗ trợ.
6. [SAP Learning — Developing the Virtualization Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/developing-the-virtualization-layer_cb05bc87-59e8-40f3-929a-760073a456d1): CompositeProvider, union/join và lớp ảo giữa persistence với Query.
7. [SAP Help — Modeling Analytic Queries](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3281b40a1b8f409b9c72a0f980e14af2.html): các thành phần định nghĩa phân tích dataset InfoProvider.
