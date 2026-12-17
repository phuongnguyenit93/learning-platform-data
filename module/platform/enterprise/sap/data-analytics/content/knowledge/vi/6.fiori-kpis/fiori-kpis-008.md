# Đối chiếu KPI trên thẻ với truy vấn nguồn cùng bộ lọc

> **Trọng tâm bài học:** đối chiếu giá trị gốc trên thẻ Fiori với đúng truy vấn nguồn, bộ lọc có hiệu lực và tập khóa chứng từ giải thích được con số đó. **Nguyên tắc cốt lõi:** chỉ kết luận khớp khi hai đường đọc cùng ngữ nghĩa, quyền, đơn vị và mốc dữ liệu; ảnh chụp giống nhau hoặc tổng tiền bằng nhau chưa chứng minh tập dòng đúng.

## Mục tiêu học tập

- Ghi được hồ sơ đối chiếu gồm KPI/evaluation, nguồn, measure, bộ lọc, tham số, người dùng và thời điểm dữ liệu.
- Phân biệt giá trị gốc với số đã rút gọn, tiền tệ, đơn vị và độ chính xác hiển thị.
- Tái hiện một phép tổng hợp bằng đúng truy vấn hoặc dịch vụ nguồn, thay vì cộng tùy ý dữ liệu xuất ra.
- Khoanh vùng sai lệch giữa dữ liệu, tổng hợp, request, phân quyền, điều hướng và hiển thị.
- Giải thích chênh lệch bằng chứng từ hoặc khóa dòng, không chỉ bằng ảnh chụp hai tổng số.

## 1. Hai con số chỉ so sánh được khi trả lời cùng một câu hỏi

Một thẻ Fiori hiển thị `1,25 M EUR`, còn bảng truy vấn có tổng `1.254.400,00 EUR`. Chúng có thể hoàn toàn khớp: thẻ rút gọn số tới hai chữ số thập phân theo triệu. Ngược lại, hai màn hình cùng hiện `1,25 M` vẫn có thể sai khác ở giá trị gốc hoặc lấy dữ liệu thuộc hai phạm vi khác nhau.

Mục tiêu của đối chiếu không phải làm cho hai chuỗi ký tự giống nhau. Cần chứng minh rằng thẻ và truy vấn nguồn cùng tính **một đại lượng, trên cùng tập dữ liệu hợp lệ, bằng cùng quy tắc tính, trong cùng ngữ cảnh thực thi**. Sau đó mới kiểm tra cách định dạng và tô màu.

Trong SAP Smart Business, evaluation gắn KPI với tham số, điều kiện lọc và các thiết lập đánh giá. Vì vậy, tên KPI hay tên thẻ không đủ làm căn cứ xác định phạm vi dữ liệu. Cần tìm đúng evaluation đang hoạt động và nguồn dữ liệu thực sự mà nó sử dụng. [SAP Help: Create Evaluation](https://help.sap.com/docs/SAP_ERP/cb3c98afe5644b8aaf3c7f36f0e1f54f/69d05e5683c6f64ee10000000a44538d.html?locale=en-US&state=PRODUCTION&version=6.18.latest)

Bài học tập trung vào đối chiếu một KPI tổng hợp trên thẻ với kết quả nguồn, truy vết chênh lệch và thu thập bằng chứng nghiệm thu. Không hướng dẫn tạo lại toàn bộ KPI, cấu hình catalog hay phát triển một ứng dụng Fiori mới.

## 2. Xác định đúng loại thẻ và đúng đường dữ liệu

Không phải mọi ô vuông có một con số trên launchpad đều là KPI tile của Smart Business. Một dynamic app launcher có thể gọi dịch vụ riêng để lấy giá trị; một trang phân tích có thể hiển thị KPI được tính trong ngữ cảnh bộ lọc của chính trang đó. Cách tìm request, refresh và điều hướng phụ thuộc loại ứng dụng, phiên bản và kiến trúc triển khai.

Trước khi kiểm tra, ghi rõ sản phẩm, phiên bản và loại visualization đang dùng. Với hệ thống không dùng Smart Business evaluation, thay trường `Evaluation ID` trong hồ sơ bằng định danh cấu hình tương đương; không cố tìm một đối tượng mà ứng dụng không có.

Trong phạm vi Smart Business, SAP mô tả thẻ số hiển thị giá trị tổng hợp của main measure của evaluation, và thẻ có thể điều hướng tới generic drill-down hoặc ứng dụng khác. Do đó ứng dụng mở sau khi bấm thẻ không đương nhiên là phép kiểm chứng độc lập của cùng request. [SAP Help: Configure KPI Tiles](https://help.sap.com/docs/smart-business-service/smart-business-service-modeler-apps/configure-kpi-tiles)

```mermaid
flowchart TD
    A["Định danh thẻ và evaluation đang hoạt động"] --> B["Thu ngữ cảnh và request lấy số"]
    B --> C["Chốt nguồn dữ liệu và measure"]
    C --> D["Tái hiện truy vấn cùng ngữ nghĩa"]
    D --> E["So giá trị gốc và phạm vi dòng"]
    E --> F{"Giá trị gốc khớp?"}
    F -- Không --> G["Phân rã chênh lệch tới chứng từ"]
    F -- Có --> H["Kiểm tra scale đơn vị và làm tròn"]
    G --> I["Sửa đúng lớp rồi kiểm thử lại"]
    H --> J["Lưu bằng chứng nghiệm thu"]
    I --> J
```

### Ba đường đối chiếu thường gặp

| Đường kiểm chứng | Điều nó giúp xác nhận | Điều chưa thể mặc nhiên kết luận |
|---|---|---|
| Thẻ ↔ response cấp số cho chính thẻ | Request đúng, frontend diễn giải giá trị đúng | Nguồn và công thức nghiệp vụ đã đúng |
| Response thẻ ↔ cùng truy vấn nguồn, cùng ngữ cảnh | Tham số, bộ lọc, quyền và phép tổng hợp tương đương | Mô hình nguồn không bị nhân bản hay thiếu chứng từ |
| Tổng nguồn ↔ danh sách khóa chứng từ và phép tính độc lập | Tập dữ liệu và logic nghiệp vụ trong mẫu đã đúng | Mọi tổ hợp dữ liệu ngoài mẫu đều đúng |

Một nghiệm thu tốt cần cả đường thực thi và đường giải thích nghiệp vụ. Gọi lại cùng một request có thể tái hiện lỗi rất ổn định, nhưng không chứng minh công thức bên dưới là công thức doanh nghiệp đã duyệt.

## 3. Lập hợp đồng đối chiếu trước khi chạy

Có thể biểu diễn một lượt kiểm chứng bằng bộ thông tin sau:

```text
C = (System, Client, Source, Version, Measure, Grain,
     Parameters, EffectiveFilters, UserAuthorization,
     CurrencyAndUnit, CalculationRule, DataCut)
```

`Grain` là mức chi tiết của một bản ghi nguồn, chẳng hạn một dòng hóa đơn. `DataCut` là mốc dữ liệu hoặc snapshot được hai phép đọc cùng sử dụng, không chỉ là giờ chụp màn hình.

Trong mô hình thực hành, đặt:

```text
K_source = Aggregate(AuthorizedRows(Source, User), C)
K_response = giá trị gốc dịch vụ trả cho thẻ
K_display  = Format(K_response, scale, decimals, locale, unit)
```

Điều kiện khớp là:

1. `C` của hai đường đọc tương đương về ý nghĩa, kể cả điều kiện không hiện trên màn hình.
2. `K_response` khớp `K_source` theo độ chính xác đã thỏa thuận.
3. `K_display` là kết quả định dạng đúng của `K_response`.

Không dùng sai số hiển thị để bỏ qua chênh lệch ở lớp dữ liệu. Trong toàn bộ hồ sơ nghiệm thu, `Delta` được quy ước là **thẻ trừ nguồn**. Khi phân tích một truy vấn nguồn bị biến đổi so với baseline ở phần 7 và Bài 4, dùng tên riêng `Delta_bien_the` và luôn ghi rõ hai vế; không đổi dấu ngầm giữa các bảng.

### Mẫu hồ sơ đối chiếu

| Nhóm | Thông tin phải ghi | Ví dụ câu hỏi cần trả lời |
|---|---|---|
| Đối tượng | Tile ID, KPI ID, Evaluation ID hoặc cấu hình tương đương, phiên bản active | Có đang mở nhầm thẻ đã lưu cá nhân không? |
| Nguồn | System alias/đích kết nối, client/tenant, service, entity set hoặc analytical query | Hai lệnh có cùng đi tới hệ thống không? |
| Measure | Tên kỹ thuật, định nghĩa nghiệp vụ, dấu, công thức | Là net amount, gross amount hay số chứng từ? |
| Mức chi tiết | Khóa dòng, các chiều đang group, quy tắc loại trùng | Một hóa đơn nhiều dòng được tính thế nào? |
| Thời gian | Trường ngày, khoảng ngày, key date, lịch tài chính, múi giờ nếu cần | Đang lọc ngày hạch toán hay ngày hóa đơn? |
| Tham số | Toàn bộ input parameter, kể cả giá trị mặc định/động | Ngày tỷ giá có bằng ngày lọc không? |
| Bộ lọc | Các điều kiện include/exclude, khoảng giá trị, điều kiện cố định và mặc định | Hai công ty là OR trong một chiều hay hai điều kiện AND? |
| Quyền | Người dùng hiệu lực, phạm vi tổ chức, đường thực thi | Request dùng quyền người đăng nhập hay tài khoản dịch vụ? |
| Đơn vị | Currency type, target currency, đơn vị, quy tắc quy đổi | Đang so tiền chứng từ với tiền báo cáo không? |
| Mốc dữ liệu | Thời điểm đọc, snapshot/watermark nếu có, nhịp cập nhật | Có chứng từ mới giữa hai phép đọc không? |
| Hiển thị | Scale, decimals, locale, hậu tố | `1,25 M` có nghĩa gì trong cấu hình này? |
| Bằng chứng | Request đã khử thông tin xác thực, response, tập khóa, delta | Người khác có tái hiện được không? |

## 4. “Cùng bộ lọc” là cùng bộ lọc có hiệu lực

### 4.1. Đừng chỉ so những ô đang hiện trên filter bar

Hai màn hình đều ghi `CompanyCode = 1000` nhưng vẫn có thể khác nhau do:

- Một evaluation cố định thêm sales organization; màn hình nguồn không có điều kiện đó.
- Một bên lấy ngày hạch toán, bên kia lấy ngày hóa đơn dù nhãn đều dịch là “Ngày”.
- Một bên nhận input parameter để tính key date; bên kia chỉ thêm điều kiện lọc sau khi đã tính measure.
- Bộ lọc mặc định, variant cá nhân hoặc giá trị từ launchpad được áp dụng thêm.
- Người dùng chỉ được đọc một phần công ty hoặc phạm vi tổ chức.
- Một bên mặc định loại chứng từ hủy, bên kia giữ cả chứng từ gốc và đảo theo mô hình netting.
- Một bên lọc top N, điều kiện trên measure hoặc một visual filter làm thay đổi tập trình bày.

Tài liệu SAP S/4HANA Cloud về generic report nêu rằng visualization chịu cả các giá trị lọc được cấu hình và những giá trị có trong thiết lập launchpad. Khi áp dụng cho hệ thống cụ thể, cần kiểm tra hành vi của đúng ứng dụng và release, không suy rộng thành một cơ chế mặc định giống nhau ở mọi thẻ. [SAP Help: Creating Generic Report Applications](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/5c9d216318ed4b3d9b083f69119c3225.html)

### 4.2. Phân biệt tham số nguồn với điều kiện lọc

Tham số có thể quyết định cách nguồn dựng dữ liệu: ngày quy đổi, key date, kỳ hoặc loại tỷ giá. Điều kiện lọc thường chọn bản ghi từ kết quả mà nguồn cung cấp. Không được tự thay một tham số bằng một điều kiện có tên tương tự rồi coi chúng tương đương.

Ví dụ: `P_KeyDate = 2026-11-30` dùng để tính số dư tại ngày chốt không tương đương với lấy số dư hiện tại và lọc các chứng từ có ngày nhỏ hơn `2026-11-30`. Những giao dịch được thanh toán hoặc đảo sau ngày chốt có thể khiến hai cách cho kết quả khác nhau.

Ví dụ này giải thích nguyên tắc, không yêu cầu đổi KPI của bài sang KPI công nợ. Với KPI giá trị hóa đơn ở phần thực hành, tham số tiền báo cáo và quy tắc tỷ giá phải được giữ nguyên.

### 4.3. Chuẩn hóa điều kiện theo ngữ nghĩa

Trước khi so request, viết bảng điều kiện rõ ràng:

```text
CompanyCode IN {1000}
AND SalesOrganization IN {VN01}
AND PostingDate >= 2026-11-01
AND PostingDate <= 2026-11-30
AND PostingState = POSTED
```

Trong một chiều, tập `{1000, 2000}` nghĩa là chấp nhận một trong hai công ty. Nếu request lại tạo `CompanyCode = 1000 AND CompanyCode = 2000`, tập kết quả thông thường sẽ rỗng. Phải ghi cả toán tử, include/exclude và cận khoảng, không chỉ chép các giá trị chọn.

Với trường ngày thuần túy, không tự thêm múi giờ. Với timestamp, cần ghi múi giờ nghiệp vụ và chuyển cận ngày đúng sang thời gian nguồn, thường dùng khoảng nửa mở `[đầu ngày, đầu ngày kế tiếp)`. “Đến 30/11” nhưng thực tế chỉ tới `30/11 00:00:00` có thể bỏ gần cả ngày cuối.

Các giá trị động như “tháng hiện tại” phải được giải ra ngày cụ thể trong hồ sơ test. Hai lượt chạy ở hai phía của ranh giới tháng không còn cùng bộ lọc, dù cùng chọn một nhãn.

## 5. Tái hiện đúng phép đọc nguồn

### Bước 1. Ghi nhận request thực tế cấp số cho thẻ

Trong môi trường kiểm thử được phép, dùng công cụ mạng của trình duyệt hoặc công cụ hỗ trợ được quản trị cho phép để xác định request khi thẻ tải hoặc refresh. Nếu có nhiều request trong batch, tìm đúng request con trả measure của thẻ, không lấy nhầm request tải metadata hay cấu hình.

Ghi lại endpoint, tên nguồn, tham số, điều kiện và cấu trúc response. Chỉ giữ bằng chứng cần thiết; che cookie, bearer token, mã phiên, dữ liệu cá nhân và nội dung chứng từ không thuộc phạm vi test. Không gửi file HAR chứa thông tin xác thực vào ticket công khai.

Không tự sửa payload trong trình duyệt rồi gọi đó là “request thẻ”. Một bản replay đã thay đổi bộ lọc phải được gắn nhãn là một lượt kiểm chứng khác.

### Bước 2. Kiểm tra cấu hình active và ngữ cảnh runtime

Đối chiếu định danh request với evaluation/cấu hình đang hoạt động. Ghi nhận phiên bản được triển khai, variant đang dùng và giá trị runtime đã giải ra. Một ảnh chụp cấu hình chưa active không chứng minh được cấu hình đã phục vụ người dùng.

Nếu bấm thẻ để mở drill-down, chụp bộ lọc khi vừa mở, trước khi đổi gì. Nếu đổi filter trong drill-down, xem đó là ngữ cảnh mới. SAP mô tả generic drill-down cập nhật giá trị tổng hợp, mini chart và view đang hiển thị khi thay đổi giá trị lọc. Vì vậy không dùng tổng sau khi đổi filter để buộc thẻ trước khi đổi phải bằng nó. [SAP Help: Configure KPI Drill-Down](https://help.sap.com/docs/SAP_Smart_Business_Service/352c8328eab24b80be4bf876355d340c/92c54277b1cd41a38b29930ccdedd5b7.html)

### Bước 3. Chọn công cụ nguồn tương đương

Ưu tiên công cụ chạy đúng analytical query hoặc dịch vụ đã cấp số, với quyền và tham số tương đương. Tên công cụ và khả năng truy cập phụ thuộc hệ thống; không phải SAP S/4HANA Cloud Public Edition nào cũng cho phép các giao dịch kỹ thuật như hệ on-premise.

Đọc thẳng bảng nền hoặc preview một CDS view có thể hữu ích để truy vết dòng, nhưng chưa chắc thực hiện đầy đủ ngữ nghĩa của analytical engine. Với measure tính công thức hoặc exception aggregation, tổng do engine tính có thể không bằng tổng các ô chi tiết. Cần kiểm tra quy tắc aggregate và thứ tự tính của đúng query. [SAP Help: OLAP — Exception Aggregation](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361385713.html)

Đối với KPI `SUM` cộng được trong mẫu thực hành bên dưới, phép tính độc lập từ các dòng đã chuẩn hóa là một đường kiểm chứng hợp lệ. Với KPI tỷ lệ, snapshot cuối kỳ, đếm phân biệt hoặc trung bình ngoại lệ, không sao chép cách `SUM` này một cách máy móc.

### Bước 4. So sánh dữ liệu ở độ chính xác gốc

Lấy `K_response` trước khi scale và làm tròn; lấy `K_source` với cùng đơn vị và độ chính xác. Ghi:

```text
Delta = K_response - K_source
```

Nếu thẻ là tổng tiền theo đơn vị EUR và hai đường dùng cùng các giá trị hai chữ số thập phân trong snapshot, mẫu này yêu cầu `Delta = 0,00 EUR`. Không tự đặt ngưỡng 1% hay 1.000 EUR vì “thẻ chỉ hiện số tròn”.

Khi hệ thống thực có quy đổi với độ chính xác khác, chủ sở hữu KPI phải thống nhất chính sách làm tròn và sai số chấp nhận trước khi nghiệm thu. Phải giải thích sai số bằng phép tính cụ thể, không dùng ngưỡng như một cách che lỗi.

### Bước 5. Kiểm tra đủ dữ liệu nếu xuất chi tiết

Một bảng hiện 100 dòng không chứng minh nguồn chỉ có 100 dòng. Khi dịch vụ phân trang, response có thể là một phần của collection và trả next link để đọc tiếp; cần hoàn tất các trang theo cơ chế của dịch vụ. Kiểm tra thêm giới hạn export, top N và việc tổng được tính cho toàn bộ dữ liệu hay phần đang tải. [SAP Help: Response Size Reduction Via $skiptoken](https://help.sap.com/docs/ABAP_PLATFORM_NEW/68bf513362174d54b58cddec28794093/0de0316a3eed4407800eae966b1ceb53.html)

Không cộng cả dòng subtotal và các dòng con. Với measure `SUM`, chỉ cộng mỗi khóa dòng một lần ở đúng grain; với measure không cộng được, dùng kết quả tổng theo ngữ nghĩa query và giữ các thành phần cần để giải thích.

## 6. Ví dụ hoàn chỉnh: đối chiếu giá trị hóa đơn thuần đã hạch toán

Toàn bộ dữ liệu, tên kỹ thuật và tỷ giá trong phần này là **giả lập cho bài học**, không phải số liệu thật, tên CDS chuẩn hay cấu hình mặc định SAP. Không cần truy cập hệ thống thật để giải các bài tập.

### 6.1. Hợp đồng nghiệp vụ

Doanh nghiệp kiểm tra thẻ “Giá trị hóa đơn thuần đã hạch toán”. KPI đo tổng giá trị thuần của các dòng hóa đơn đủ điều kiện trong kỳ, đã chuẩn hóa dấu và quy đổi sang EUR. Thuế không thuộc measure này.

- Nguồn ngữ nghĩa giả lập: `ZLAB_BillingItemFact`.
- Measure: `NetBilledAmountEUR`, aggregate `SUM`.
- Grain: một dòng hóa đơn; khóa là `(BillingDocument, BillingDocumentItem)`.
- Phạm vi: `CompanyCode = 1000`, `SalesOrganization = VN01`.
- Trường ngày lọc: **PostingDate**, từ `2026-11-01` đến `2026-11-30`, hai cận đều gồm.
- Chỉ nhận `PostingState = POSTED`; không nhận draft.
- Phương án hủy đã duyệt trong mẫu: giữ cả hóa đơn gốc và chứng từ hủy đã hạch toán, theo dấu đối ứng. Không lọc riêng một phía của cặp.
- Tiền báo cáo là EUR. Hóa đơn EUR giữ nguyên; dòng USD dùng tỷ giá giả lập `1 USD = 0,88 EUR` của quy tắc `LAB` tại ngày hạch toán. Dòng USD `250.000,00` đã được nguồn chuẩn hóa thành `220.000,00 EUR`.
- Snapshot giả lập đã đóng: `2026-12-01T02:00:00Z`. Không có bản ghi thay đổi trong suốt lượt đối chiếu.
- Người dùng kiểm thử `LAB_U1000` được phép đọc đầy đủ phần công ty 1000 trong mẫu. Tài khoản không có quyền công ty 2000.
- Evaluation giả lập `EVAL_NET_BILL_1000_NOV` sử dụng đúng phạm vi này; thẻ minh họa scale triệu, hai số thập phân.

`LAB` không phải khẳng định về một loại tỷ giá có sẵn trong mọi hệ thống SAP. Trong triển khai thật cần dùng loại và ngày quy đổi đã cấu hình. SAP có ví dụ analytical query truyền riêng source currency, target currency, exchange rate date và exchange rate type cho phép quy đổi; đây là các thông tin không nên bỏ khỏi hồ sơ đối chiếu. [SAP Help: Restricted Measures with Currency Conversion](https://help.sap.com/docs/abap-cloud/abap-analytics/example-restricted-measures-with-currency-conversion-117f893f9af64ae38b3a495aea12200c)

### 6.2. Dữ liệu nguồn

Để bảng gọn, mỗi dòng có item `10`; cột mã là `BillingDocument`. Giá trị tiền dùng dấu chấm tách nghìn và dấu phẩy thập phân. Cột `EUR chuẩn hóa` đã áp dụng dấu và quy tắc quy đổi, là measure cần cộng.

| Mã | Công ty | Sales org | BillingDate | PostingDate | Trạng thái | Loại | Tiền chứng từ | EUR chuẩn hóa |
|---|---|---|---|---|---|---|---:|---:|
| B101 | 1000 | VN01 | 2026-11-03 | 2026-11-03 | POSTED | Hóa đơn | 720.000,00 EUR | 720.000,00 |
| B102 | 1000 | VN01 | 2026-11-11 | 2026-11-12 | POSTED | Hóa đơn | 360.000,00 EUR | 360.000,00 |
| C103 | 1000 | VN01 | 2026-11-15 | 2026-11-15 | POSTED | Ghi giảm | -45.600,00 EUR | -45.600,00 |
| B104 | 1000 | VN01 | 2026-11-18 | 2026-11-18 | POSTED | Hóa đơn | 250.000,00 USD | 220.000,00 |
| B105 | 2000 | VN01 | 2026-11-19 | 2026-11-19 | POSTED | Hóa đơn | 150.000,00 EUR | 150.000,00 |
| B106 | 1000 | VN01 | 2026-11-01 | 2026-10-31 | POSTED | Hóa đơn | 80.000,00 EUR | 80.000,00 |
| B107 | 1000 | VN01 | 2026-11-30 | 2026-12-01 | POSTED | Hóa đơn | 64.000,00 EUR | 64.000,00 |
| B108 | 1000 | VN01 | 2026-11-22 | 2026-11-22 | DRAFT | Hóa đơn | 200.000,00 EUR | 200.000,00 |
| B109 | 1000 | VN02 | 2026-11-23 | 2026-11-23 | POSTED | Hóa đơn | 50.000,00 EUR | 50.000,00 |
| B110 | 1000 | VN01 | 2026-11-20 | 2026-11-20 | POSTED | Hóa đơn gốc của cặp hủy | 70.000,00 EUR | 70.000,00 |
| R111 | 1000 | VN01 | 2026-11-21 | 2026-11-21 | POSTED | Hủy B110 | -70.000,00 EUR | -70.000,00 |

Phần nguồn chứa B105 để giải thích phạm vi quyền và đối chiếu tổng kiểm soát. Khi thực hiện dưới `LAB_U1000`, không được tìm cách vượt quyền để lấy B105. Giá trị B105 trong bài là dữ kiện giả lập công khai của bài tập, không phải dữ liệu bị hạn chế vừa trích từ hệ thống.

### 6.3. Xác định tập khóa và tính tổng

Các khóa đạt điều kiện là:

```text
(B101,10), (B102,10), (C103,10),
(B104,10), (B110,10), (R111,10)
```

Các dòng bị loại:

| Dòng | Lý do loại khỏi KPI |
|---|---|
| B105 | Không thuộc công ty 1000; người dùng mẫu cũng không có quyền công ty 2000 |
| B106 | PostingDate ở tháng 10, dù BillingDate ở tháng 11 |
| B107 | PostingDate ở tháng 12, dù BillingDate ở tháng 11 |
| B108 | Chưa hạch toán, là draft |
| B109 | Sales organization VN02, không phải VN01 |

Tính độc lập:

```text
K_source
= 720.000,00 + 360.000,00 - 45.600,00 + 220.000,00
  + 70.000,00 - 70.000,00
= 1.254.400,00 EUR

Số dòng hợp lệ = 6
Số hóa đơn/dòng không được dùng thay cho tổng giá trị tiền.
```

Không cộng `250.000 USD` trực tiếp với các dòng EUR. Không loại B104 chỉ vì tiền chứng từ của nó không phải EUR: hợp đồng yêu cầu tiền báo cáo EUR, không yêu cầu chỉ nhận hóa đơn có tiền chứng từ EUR.

### 6.4. Biểu diễn truy vấn logic

Đoạn SQL dưới đây là **mã minh họa trên nguồn ngữ nghĩa giả lập**. Nó không phải lệnh chạy trực tiếp trên một bảng SAP chuẩn, không thay thế analytical engine hay cơ chế phân quyền và không cần triển khai để giải bài.

```sql
SELECT
    SUM(NetBilledAmountEUR) AS KPIAmountEUR,
    COUNT(*)               AS EligibleItemRows
FROM ZLAB_BillingItemFact
WHERE CompanyCode = '1000'
  AND SalesOrganization = 'VN01'
  AND PostingDate >= DATE '2026-11-01'
  AND PostingDate <= DATE '2026-11-30'
  AND PostingState = 'POSTED';
```

Khi triển khai thật, dùng cú pháp mà công cụ và nguồn hỗ trợ. Giữ nguyên điều kiện ở nguồn chuẩn hóa; không lấy số tiền thô rồi tự áp lại tỷ giá lần thứ hai. Bổ sung kiểm tra uniqueness ở khóa dòng để bảo đảm join với dữ liệu phụ không làm nhân bản measure.

Một response bằng chứng giả lập tối thiểu có thể được ghi lại như sau; đây không phải schema bắt buộc của OData hay Smart Business:

```json
{
  "evaluation": "EVAL_NET_BILL_1000_NOV",
  "measure": "NetBilledAmountEUR",
  "rawValue": "1254400.00",
  "currency": "EUR",
  "eligibleItemRows": 6,
  "snapshot": "2026-12-01T02:00:00Z"
}
```

Response thực có thể chứa nhiều dòng, metadata đơn vị, kiểu decimal dạng chuỗi hoặc một cấu trúc khác. Cần đọc metadata và hợp đồng dịch vụ thật; không tự giả định luôn tồn tại các field trong JSON minh họa.

### 6.5. Kiểm tra hiển thị và quyết định nghiệm thu

Với cấu hình triệu và hai chữ số thập phân trong bài:

```text
Giá trị gốc      = 1.254.400,00 EUR
Chia scale triệu = 1,2544 M EUR
Hiển thị        = 1,25 M EUR
```

Thẻ `1,25 M EUR` và bảng nguồn `1.254.400,00 EUR` đạt phần so sánh giá trị nếu response gốc là `1254400.00`, cùng snapshot và cùng hợp đồng. Không ghi lỗi “thẻ thiếu 4.400 EUR” do lấy `1,25 × 1.000.000` rồi trừ cho tổng thật.

Ngược lại, response `1250000.00` cũng có thể hiện `1,25 M`, nhưng chênh `-4.400,00 EUR` so với nguồn. Trường hợp này **không đạt**, dù ảnh chụp thẻ trông như nhau.

Tiêu chí nghiệm thu của mẫu:

- Tập khóa gồm đúng sáu dòng được liệt kê, không chỉ tổng tiền khớp tình cờ.
- `K_response = K_source = 1.254.400,00 EUR` và `Delta = 0,00 EUR`.
- B104 chỉ quy đổi một lần; C103 và R111 giữ đúng dấu.
- B110/R111 không làm sai tổng và vẫn hiện diện theo hợp đồng netting.
- Thẻ hiển thị `1,25 M EUR` theo cấu hình mẫu, không gắn nhãn USD hay đơn vị khác.
- Nguồn, người dùng, bộ lọc có hiệu lực và snapshot được ghi lại đủ để tái hiện.

### 6.6. Hồ sơ nghiệm thu đầu-cuối và quyết định thiết kế

Sản phẩm bàn giao của lượt mẫu là hồ sơ `RECON_NET_BILL_NOV_01`, không chỉ ảnh thẻ. Đầu vào là toàn bộ fixture 11 dòng ở trên, hợp đồng tại 6.1 và snapshot đã đóng. Người kiểm thử nhận request đã khử thông tin xác thực, xác minh evaluation active, chạy lại nguồn dưới `LAB_U1000`, đối chiếu sáu khóa rồi kiểm tra phần hiển thị. Bản ghi kết quả hoàn chỉnh có thể lập như sau:

| Trường bằng chứng | Kết quả của lượt baseline |
|---|---|
| Đối tượng và nguồn | `EVAL_NET_BILL_1000_NOV` → `ZLAB_BillingItemFact` → `SUM(NetBilledAmountEUR)` |
| Phạm vi có hiệu lực | Công ty 1000; VN01; PostingDate 01–30/11/2026; POSTED |
| Quyền và mốc dữ liệu | `LAB_U1000`, chỉ công ty 1000; `2026-12-01T02:00:00Z` |
| Tập khóa | B101/10, B102/10, C103/10, B104/10, B110/10, R111/10; sáu khóa duy nhất |
| Giá trị trước định dạng | Nguồn `1254400.00 EUR`; response thẻ `1254400.00 EUR`; `Delta = 0.00 EUR` |
| Giá trị trình bày | `1,25 M EUR`; scale triệu, hai chữ số thập phân |
| Kết luận và dấu vết | Đạt baseline; lưu cấu hình active, điều kiện thực thi, response và bảng khóa đã khử dữ liệu không cần thiết |

Bốn quyết định thiết kế giải thích vì sao hồ sơ này đủ sức phát hiện lỗi:

1. **So giá trị gốc trước rồi mới so định dạng:** response `1250000.00` sẽ bị loại dù cũng hiện `1,25 M`; không lấy độ làm tròn của ảnh làm ngưỡng sai số dữ liệu.
2. **Giữ cả tổng và tập khóa duy nhất:** B110/R111 triệt tiêu về tiền nhưng không triệt tiêu nghĩa vụ kiểm chứng tính đầy đủ; mất cả hai là lỗi tập dòng, không được ghi đạt toàn bộ.
3. **Chốt PostingDate, quy tắc tiền và quyền trong cùng hợp đồng:** B106/B107 không được vào kỳ, B104 chỉ quy đổi một lần và B105 không được lộ qua đường kiểm chứng. Chỉ ghi “tháng 11, EUR” sẽ không phát hiện đủ ba nhóm lỗi này.
4. **Cố định snapshot và sửa từng lớp riêng:** một thay đổi request được ghi thành lượt mới, giữ baseline để kiểm tra hồi quy; không xóa cache hoặc nới quyền trước khi lưu bằng chứng chênh lệch.

Các tiêu chí Given–When–Then dưới đây chuyển kết luận thành điều kiện kiểm thử có thể giao lại:

| Ca | Given | When | Then |
|---|---|---|---|
| Baseline | Fixture, quyền và hợp đồng 6.1 không đổi | Đọc thẻ và nguồn cùng snapshot | Đúng sáu khóa, hai raw value đều `1254400.00 EUR`, delta 0 và hiển thị `1,25 M EUR` |
| Lệch ngày | Thẻ giữ PostingDate tháng 11, truy vấn nguồn dùng BillingDate tháng 11 | Đối chiếu raw và khóa | Nguồn thêm B106/B107, tổng `1398400.00`; `Delta = -144000.00 EUR`; không đạt. Sửa field ngày, chạy lại baseline phải trở về sáu khóa và delta 0 |
| Tổng khớp tình cờ | Một kết quả nguồn thiếu cả B110/R111 | So tổng rồi so tập khóa | Tiền vẫn bằng baseline nhưng chỉ còn bốn khóa; ghi đạt phần tổng, không đạt tính đầy đủ; khôi phục hai khóa theo netting rồi kiểm tra lại |
| Không có response hợp lệ | Request lỗi hoặc chưa lấy được dữ liệu | Người kiểm thử muốn điền số 0 | Ghi chưa đủ bằng chứng/lỗi request, không coi là tổng 0 và không cho qua bước nghiệm thu |

Chỉ đóng lượt baseline sau khi các điều kiện giá trị, tập khóa, quyền và trình bày đều đạt. Nếu một nhánh lỗi xuất hiện, ghi rõ bước không đạt và bằng chứng phải thu lại sau sửa; không sửa định nghĩa KPI ngay trong phiếu để hợp thức hóa kết quả.

## 7. Truy vết chênh lệch bằng các ca độc lập

Các ca dưới đây **độc lập**, mỗi ca bắt đầu lại từ baseline `1.254.400,00 EUR`. Không cộng chênh lệch của các ca để suy ra một “tổng lỗi” chung. Bảng này dùng `Delta_bien_the = K_truy_van_bien_the - K_baseline`, tức mức tăng/giảm của kết quả sai so với giá trị chuẩn. Nếu thẻ giữ baseline mà nguồn bị biến đổi thì `Delta = K_response - K_source = -Delta_bien_the`; hai tên này không hoán đổi cho nhau.

| Ca | Thay đổi sai duy nhất | Kết quả sai | Delta_bien_the (EUR) | Bằng chứng khoanh vùng |
|---|---|---:|---:|---|
| A | Bỏ lọc sales org, thêm B109 | 1.304.400,00 | +50.000,00 | Tập khóa sai có thêm B109 |
| B | Dùng BillingDate tháng 11 thay PostingDate | 1.398.400,00 | +144.000,00 | Thêm B106 và B107, không phải lỗi làm tròn |
| C | Bỏ điều kiện POSTED, thêm B108 | 1.454.400,00 | +200.000,00 | Request thiếu điều kiện trạng thái |
| D | Lọc thêm tiền chứng từ EUR, loại B104 | 1.034.400,00 | -220.000,00 | Nhầm transaction currency với reporting currency |
| E | Loại riêng hóa đơn gốc B110 nhưng giữ R111 | 1.184.400,00 | -70.000,00 | Chính sách hủy áp dụng lệch hai phía |
| F | Join làm B102 xuất hiện hai lần | 1.614.400,00 | +360.000,00 | Khóa `(B102,10)` bị nhân bản |

### Trình tự khoanh vùng một ca thật

1. **Cố định ngữ cảnh:** lưu request và bộ lọc, không đổi nhiều thứ cùng lúc.
2. **Kiểm tra response gốc:** nếu số nguồn đúng mà thẻ sai, bắt đầu ở lớp format/đơn vị; nếu response sai, tiếp tục xuống nguồn.
3. **Phân rã theo chiều ít gây nhầm:** công ty, sales org, tháng, trạng thái và tiền tệ. Không chia nhỏ theo chiều khiến measure mất tính cộng mà vẫn cộng máy móc.
4. **So tập khóa:** tìm khóa chỉ có bên thẻ, chỉ có bên nguồn và khóa trùng.
5. **Đối chiếu giá trị trên cùng khóa:** kiểm tra dấu, quy đổi, ngày hiệu lực và số tiền.
6. **Lập bảng cầu nối:** baseline cộng/trừ từng phần có bằng chứng phải đúng bằng giá trị quan sát.
7. **Sửa đúng lớp:** bộ lọc sai sửa bộ lọc; nguồn nhân bản sửa join/grain; nhãn sai sửa presentation. Không sửa bù measure để che lỗi nguồn.
8. **Chạy lại baseline và ca biên:** xác minh lỗi biến mất mà không thay đổi các phạm vi đã đúng.

Ví dụ với ca B:

```text
1.254.400,00
+ 80.000,00  (B106 có BillingDate tháng 11, PostingDate tháng 10)
+ 64.000,00  (B107 có BillingDate tháng 11, PostingDate tháng 12)
= 1.398.400,00 EUR
```

Không chỉ kết luận “có thể do ngày”. Bảng cầu nối chỉ ra chính xác hai dòng và đúng `144.000,00 EUR` chênh lệch, nên người sửa có thể tái hiện và kiểm thử lại.

## 8. Bốn vấn đề không giải được chỉ bằng cách chép filter

### 8.1. Phân quyền dòng

CDS access control có thể giới hạn dữ liệu ngay trong phép đọc nguồn. Hai tài khoản có cùng giá trị nhập trên màn hình vẫn có thể đọc được hai tập dòng khác nhau. SAP cũng lưu ý Data Preview có thể trả ít bản ghi do access control của CDS entity. [SAP Help: Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept), [SAP Help: Previewing Data Records](https://help.sap.com/docs/ABAP_PLATFORM_NEW/f2e545608079437ab165c105649b89db/4ed2e8816e391014adc9fffe4e204223.html)

Không mặc định tài khoản developer, background user và business user tương đương. Khi không thể chạy cùng user, ghi rõ sự khác biệt và yêu cầu người có quyền phù hợp xác nhận kết quả trong phạm vi được phép. Không cấp thêm quyền hoặc bỏ kiểm soát chỉ để làm cho tổng bằng nhau.

### 8.2. Thời điểm đọc và refresh

Một thẻ tải lúc 09:00 và truy vấn chạy lúc 09:02 có thể thấy dữ liệu khác nhau. “Cùng snapshot” là điều kiện mạnh hơn “chạy gần nhau”. Trong kiểm thử, dùng bộ dữ liệu đóng, mốc dữ liệu đáng tin cậy hoặc cửa sổ không có biến động nếu kiến trúc hỗ trợ; nếu không, phải lưu các giao dịch phát sinh giữa hai lần đọc để giải thích.

Dynamic app launcher có cơ chế refresh theo cấu hình; trong tài liệu của SAP UI add-on được dẫn, giá trị refresh bằng 0 nghĩa là chỉ cập nhật khi tải. Không áp dụng thông số này như mặc định cho mọi Smart Business tile hoặc mọi phiên bản launchpad. Kiểm tra đúng cấu hình đang dùng trước khi cho rằng chờ thêm vài giây sẽ làm thẻ mới hơn. [SAP Help: Dynamic App Launcher Tiles](https://help.sap.com/docs/UI_ADD-ON_FOR_SAP_NETWEAVER_20/4f273053290344b3837b6b426057303d/92dda11afc814a538a8ec626f4a74c8d.html?locale=en-US&state=PRODUCTION&version=2.10)

Refresh frontend không bảo đảm dữ liệu replicate hay extract ở lớp sau đã cập nhật. Nếu KPI dựa trên dữ liệu đưa sang Datasphere hoặc BW/4HANA, cần ghi mốc nạp dữ liệu mà nguồn đó cung cấp; không đối chiếu với SAP giao dịch tại thời điểm mới hơn rồi kết luận frontend sai.

### 8.3. Tổng của tỷ lệ không phải tổng các tỷ lệ

Giả sử một KPI khác đo tỷ lệ hóa đơn đúng hạn. Hai nhóm có dữ kiện:

| Nhóm | Đúng hạn | Tổng hóa đơn | Tỷ lệ |
|---|---:|---:|---:|
| A | 90 | 100 | 90% |
| B | 1 | 10 | 10% |

Tỷ lệ chung là `91 / 110 × 100 = 82,7272…%`, không phải `90% + 10% = 100%` và cũng không phải trung bình đơn giản `50%`. Đây là ví dụ độc lập để chỉ ra sự cần thiết phải giữ công thức tổng, không phải một thành phần cộng vào KPI tiền của mẫu.

Với distinct count hoặc measure số dư cuối kỳ cũng phải xác định quy tắc tổng tương ứng. Việc bảng chi tiết và thẻ có cùng các dòng nhìn thấy không cho phép đổi phép tổng hợp mà vẫn gọi là đối chiếu tương đương.

### 8.4. Rỗng, không có dữ liệu và lỗi dịch vụ

Một tổng bằng 0 có thể do các dòng dương và âm triệt tiêu. Một tập rỗng có thể do không có giao dịch hoặc do quyền lọc hết. Một request lỗi có thể khiến thẻ hiện placeholder hoặc trạng thái lỗi, tùy ứng dụng. Không thay tất cả các trường hợp này bằng số 0.

Trong mẫu, nếu chỉ có B110 và R111 thì tổng bằng 0 nhưng vẫn có hai dòng hợp lệ. Nếu không có dòng nào thuộc phạm vi, hồ sơ phải ghi tập rỗng và kiểm tra cách ứng dụng biểu diễn, thay vì tạo chứng từ giả để ép thẻ hiện số.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao dễ kết luận sai | Cách sửa và kiểm thử lại |
|---|---|---|
| So `1,25 M` với `1.254.400` như hai số cùng scale | Nhầm presentation với dữ liệu | Lấy raw response; chia đúng scale; so format riêng |
| Dùng cùng nhãn “Ngày” | Hai field kỹ thuật khác nhau | Ghi tên kỹ thuật và kiểm thử chứng từ sát đầu/cuối kỳ |
| Chỉ chép bộ lọc nhìn thấy | Bỏ tham số, default, variant hoặc điều kiện cố định | Lập bảng effective filters từ runtime và cấu hình active |
| Chạy nguồn bằng tài khoản toàn quyền | Phạm vi dòng rộng hơn người dùng thẻ | Kiểm tra cùng quyền hiệu lực; không lấy admin làm chuẩn mặc định |
| Cộng tiền chứng từ nhiều currency | Số cộng không còn ý nghĩa | Dùng measure cùng reporting currency hoặc tách theo currency |
| Cộng tổng của trang đầu | Export hoặc dịch vụ chưa lấy hết dòng | Kiểm tra next link, giới hạn và số khóa đầy đủ |
| Cộng cả subtotal và detail | Đếm lại cùng measure nhiều lần | Chỉ lấy một cấp cộng hợp lệ; loại dòng subtotal khỏi phép tính dòng |
| Loại riêng một phía cặp hủy | Netting bị lệch | Theo đúng hợp đồng hủy, test cả original và reversal |
| Đổi filter trong drill-down rồi so thẻ cũ | Hai màn hình không còn cùng ngữ cảnh | Chạy lại một lượt cố định; ghi cả ngữ cảnh trước và sau đổi |
| Xóa cache ngay khi thấy lệch | Mất bằng chứng và chưa biết lớp sai | Lưu request, mốc dữ liệu và response trước; chỉ refresh theo bước kiểm soát |
| Sửa tổng bằng một offset | Che lỗi join hoặc thiếu filter | Truy vết tới khóa gây lệch và sửa tại lớp sinh lỗi |

## Bài thực hành

Dùng đúng bộ dữ liệu ở phần 6. Mỗi bài dưới đây là một lượt kiểm chứng riêng; không cộng gộp các tình huống. Tự làm trước rồi mới đọc phần tự đối chiếu.

### Bài 1. Hoàn tất hồ sơ baseline

Lập một bảng ngắn chứa measure, grain, bộ lọc, tham số tiền, người dùng và snapshot. Liệt kê sáu khóa hợp lệ, giải thích vì sao B106 và B107 bị loại, tính tổng nguồn và số hiển thị khi scale triệu với hai chữ số thập phân.

### Bài 2. Bảng nguồn cao hơn thẻ

Response gốc của thẻ là `1254400.00 EUR`. Bảng đối chiếu có tổng `1398400.00 EUR` và người kiểm thử nói đã chọn “tháng 11” ở cả hai nơi. Hãy tìm một nguyên nhân giải thích được toàn bộ chênh lệch từ dữ liệu cho sẵn, lập bảng cầu nối, tính cả nguồn trừ baseline và `Delta = thẻ - nguồn`, xác định thông tin kỹ thuật phải kiểm tra và nêu tiêu chí test lại.

### Bài 3. Hai ảnh chụp giống nhau

Hai phiên bản thẻ cùng hiển thị `1,25 M EUR`. Response phiên bản A là `1254400.00`, phiên bản B là `1250000.00`; nguồn baseline không đổi. Phiên bản nào đạt? Vì sao không thể nghiệm thu bằng ảnh? Giả sử chỉ còn ảnh chụp, người kiểm thử có đủ bằng chứng kết luận B đúng hay sai không?

### Bài 4. Sai lệch do đổi tiền và hủy

Thực hiện hai ca độc lập:

- Ca 4a: truy vấn nguồn thêm điều kiện `DocumentCurrency = EUR`. Tính tổng và `Delta_bien_the = nguồn biến thể - baseline`.
- Ca 4b: truy vấn loại riêng B110 nhưng giữ R111. Tính tổng và `Delta_bien_the` theo cùng quy ước.

Với từng ca, nêu thay đổi cần sửa. Không thay đổi hợp đồng KPI và không dùng số bù để làm tổng bằng baseline.

### Bài 5. Tổng tiền khớp nhưng tập dòng sai

Trong một bản dữ liệu bị lỗi, B110 và R111 đều biến mất khỏi kết quả. Tổng tiền vẫn bằng baseline. Có được đánh dấu phép đối chiếu nguồn đạt hoàn toàn không? Hãy phân biệt yêu cầu chỉ đo tổng tiền với yêu cầu kiểm chứng tính đầy đủ của tập khóa theo hợp đồng mẫu, ghi số khóa còn lại và đề xuất một điều kiện nghiệm thu lại sau sửa.

## Câu hỏi tự kiểm tra

1. Tại sao cùng CompanyCode trên filter bar chưa đủ để chứng minh cùng phạm vi dữ liệu?
2. Tại sao query preview hoặc đọc bảng nền chưa chắc thay thế được analytical query của KPI?
3. Cần làm gì với bộ lọc “tháng hiện tại” để người khác tái hiện lượt test sau này?
4. Vì sao B104 phải được nhận vào KPI dù tiền chứng từ là USD?
5. Vì sao thay query user bằng admin không phải cách sửa lỗi đối chiếu?
6. Khi nguồn trả kết quả rỗng, có thể tự kết luận KPI bằng 0 không?
7. Khi bấm thẻ sang ứng dụng khác, cần kiểm tra gì trước khi so tổng?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành: 5/5 bài</summary>

**Bài 1:** Measure là `SUM(NetBilledAmountEUR)` tại grain một dòng hóa đơn, khóa `(BillingDocument, BillingDocumentItem)`. Phạm vi công ty 1000, sales org VN01, `PostingDate` thuộc tháng 11/2026 và trạng thái POSTED. Tiền báo cáo EUR, quy tắc tỷ giá giả lập LAB theo ngày hạch toán; user LAB_U1000, snapshot `2026-12-01T02:00:00Z`. Sáu khóa là B101/10, B102/10, C103/10, B104/10, B110/10, R111/10. B106 hạch toán tháng 10, B107 tháng 12 nên bị loại. Tổng `1.254.400,00 EUR`; thẻ mẫu `1,25 M EUR`.

**Bài 2:** Chênh lệch nguồn biến thể trừ baseline là `+144.000,00 EUR`; theo quy ước thẻ trừ nguồn, `Delta = -144.000,00 EUR`. Nếu bảng dùng BillingDate, nó nhận thêm B106 `80.000,00` và B107 `64.000,00`. Cần xác minh tên field ngày trong request và cấu hình bộ lọc, không chỉ nhãn. Sửa về PostingDate; chạy lại cùng snapshot/user/phạm vi; kết quả phải trả đúng sáu khóa và `1.254.400,00 EUR`. Đây là giả thuyết được dữ liệu mẫu giải thích đầy đủ; trong hệ thống thật vẫn phải kiểm tra request để xác nhận nguyên nhân thực tế.

**Bài 3:** A khớp raw source; B lệch `-4.400,00 EUR` nên không đạt phần dữ liệu. Hai ảnh giống nhau do làm tròn. Nếu chỉ có ảnh, không đủ bằng chứng biết raw value hoặc kết luận B đúng/sai; phải lấy response và thông tin ngữ cảnh. Biết raw B và baseline như đề cho mới có thể kết luận lỗi cụ thể.

**Bài 4a:** B104 bị loại không đúng hợp đồng; tổng `1.034.400,00 EUR`, `Delta_bien_the = -220.000,00 EUR`. Bỏ điều kiện transaction currency tự thêm và giữ measure đã quy đổi EUR; không lấy tiền USD cộng trực tiếp.

**Bài 4b:** Bỏ B110 `70.000,00` nhưng giữ R111 `-70.000,00` làm tổng còn `1.184.400,00 EUR`, `Delta_bien_the = -70.000,00 EUR`. Khôi phục chính sách nhận cả hai phía đã hạch toán của cặp hủy trong mẫu. Nếu doanh nghiệp muốn chính sách khác, đó là thay đổi định nghĩa cần duyệt riêng, không sửa ngầm trong lúc nghiệm thu.

**Bài 5:** Không đạt đầy đủ theo hợp đồng mẫu vì hai khóa phải có đã biến mất, dù tác động ròng bằng 0. Có thể ghi “phần tổng tiền khớp” nhưng phần tập dữ liệu không đạt. Tổng số đơn lẻ không phát hiện được các lỗi triệt tiêu nhau; cần bằng chứng khóa và số dòng. Nguồn lỗi chỉ còn bốn khóa thay vì sáu. Điều kiện nghiệm thu lại: với cùng hợp đồng và snapshot, sau sửa nguồn phải trả đủ sáu khóa duy nhất gồm B110/R111, đồng thời giữ tổng `1.254.400,00 EUR` và delta thẻ–nguồn bằng 0.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra: 7/7 câu</summary>

1. Còn có nguồn, measure, field ngày, tham số, mặc định, điều kiện cố định, quyền và mốc dữ liệu. CompanyCode chỉ là một thành phần.
2. Đường đọc có thể không chạy cùng công thức/tổng ngoại lệ hoặc quyền như analytical query. Phải xác minh ngữ nghĩa và công cụ tương đương.
3. Giải ra ngày đầu/cuối cụ thể, ghi thời điểm và múi giờ nếu có timestamp; giữ dữ kiện đó trong hồ sơ.
4. KPI nhận giá trị tiền báo cáo EUR; dòng USD đã được chuyển thành `220.000,00 EUR` theo quy tắc mẫu.
5. Admin có thể đọc nhiều dòng hơn và thay đổi phạm vi câu hỏi. Cần kiểm tra quyền tương đương và sửa nguyên nhân, không vượt kiểm soát để ép khớp.
6. Không. Phải phân biệt tập rỗng, các dòng triệt tiêu, quyền hạn chế và lỗi request; kiểm tra cách ứng dụng biểu diễn từng trường hợp.
7. Kiểm tra nguồn, measure, tham số và filter được truyền sang, variant/default của ứng dụng đích, quyền và mốc dữ liệu. Cùng tên KPI không chứng minh cùng ngữ cảnh.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định loại thẻ, đúng KPI/evaluation hoặc cấu hình tương đương và phiên bản active.
- [ ] Đã ghi hệ thống, client/tenant, nguồn và measure kỹ thuật.
- [ ] Đã chốt grain và quy tắc tổng hợp, không cộng mù các ô hiển thị.
- [ ] Đã ghi đủ input parameter và effective filters, kể cả điều kiện không hiện trên filter bar.
- [ ] Đã ghi field ngày, cận khoảng và giá trị cụ thể của bộ lọc động.
- [ ] Đã kiểm tra user/quyền hiệu lực của cả hai đường đọc.
- [ ] Đã thống nhất đơn vị, currency type, quy đổi và độ chính xác.
- [ ] Đã cố định hoặc giải thích mốc dữ liệu và cơ chế refresh.
- [ ] Đã so raw response với raw source trước khi scale/làm tròn.
- [ ] Đã kiểm tra đủ các trang dữ liệu, không tính lại subtotal và không nhân bản khóa.
- [ ] Đã có bảng cầu nối đến chứng từ cho mọi delta chưa bằng 0.
- [ ] Đã lưu bằng chứng cần thiết, đã loại thông tin xác thực và dữ liệu không cần chia sẻ.

## Tài liệu tham khảo

Các trang dưới đây thuộc các dòng sản phẩm và phiên bản khác nhau. Dùng chúng để kiểm chứng đúng khía cạnh được nêu; trước khi thao tác hệ thống thật phải chọn tài liệu khớp release triển khai.

1. [SAP Smart Business / SAP ERP — Create Evaluation](https://help.sap.com/docs/SAP_ERP/cb3c98afe5644b8aaf3c7f36f0e1f54f/69d05e5683c6f64ee10000000a44538d.html?locale=en-US&state=PRODUCTION&version=6.18.latest): cấu thành evaluation và dữ liệu nguồn.
2. [SAP Smart Business Service — Configure KPI Tiles](https://help.sap.com/docs/smart-business-service/smart-business-service-modeler-apps/configure-kpi-tiles): main measure tổng hợp và điều hướng từ thẻ.
3. [SAP Smart Business Service — Configure KPI Drill-Down](https://help.sap.com/docs/SAP_Smart_Business_Service/352c8328eab24b80be4bf876355d340c/92c54277b1cd41a38b29930ccdedd5b7.html): thay đổi filter trong generic drill-down.
4. [SAP S/4HANA Cloud — Creating Generic Report Applications](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/5c9d216318ed4b3d9b083f69119c3225.html): filter của visualization và giá trị từ launchpad.
5. [ABAP Data Models — Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): giới hạn dữ liệu theo CDS access control.
6. [ABAP CDS Development Tools — Previewing Data Records](https://help.sap.com/docs/ABAP_PLATFORM_NEW/f2e545608079437ab165c105649b89db/4ed2e8816e391014adc9fffe4e204223.html): lưu ý về quyền khi preview dữ liệu.
7. [SAP Gateway Foundation — Response Size Reduction Via $skiptoken](https://help.sap.com/docs/ABAP_PLATFORM_NEW/68bf513362174d54b58cddec28794093/0de0316a3eed4407800eae966b1ceb53.html): kết quả phân trang và next link.
8. [SAP Support Content — OLAP: Exception Aggregation](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361385713.html): thứ tự tính và phép tổng hợp ngoại lệ.
9. [ABAP Analytics — Example Restricted Measures with Currency Conversion](https://help.sap.com/docs/abap-cloud/abap-analytics/example-restricted-measures-with-currency-conversion-117f893f9af64ae38b3a495aea12200c): thông tin nguồn/đích, ngày và loại tỷ giá.
10. [SAP UI Add-On for SAP NetWeaver 2.0 — Dynamic App Launcher Tiles](https://help.sap.com/docs/UI_ADD-ON_FOR_SAP_NETWEAVER_20/4f273053290344b3837b6b426057303d/92dda11afc814a538a8ec626f4a74c8d.html?locale=en-US&state=PRODUCTION&version=2.10): hành vi refresh của đúng loại tile và phiên bản được mô tả.
