# Cấu hình giá trị KPI cùng bộ lọc và ngữ cảnh thời gian

> **Trọng tâm bài học:** cấu hình giá trị KPI sao cho measure, bộ lọc và ngữ cảnh thời gian cùng trả lời một câu hỏi nghiệp vụ xác định. **Nguyên tắc cốt lõi:** chỉ kết luận hai con số khớp khi tái hiện được cả giá trị gốc lẫn tập dòng nguồn dưới cùng trục ngày, phạm vi quyền và mốc cập nhật dữ liệu.

## Mục tiêu học tập

1. Định nghĩa giá trị KPI từ một measure, quy tắc tổng hợp và tập chứng từ có thể truy vết.
2. Phân biệt tham số đầu vào, bộ lọc dữ liệu, mặc định giao diện và giới hạn phân quyền.
3. Cấu hình và kiểm chứng khoảng ngày cố định, khoảng ngày tương đối và ngày chốt số liệu.
4. Tái hiện một kết quả Fiori bằng danh sách dòng nguồn có cùng ngữ cảnh.
5. Thiết kế ca kiểm thử cho thay đổi bộ lọc, ngày tham chiếu, dữ liệu đến muộn và điều hướng sang báo cáo chi tiết.

## 1. Bối cảnh và phạm vi bài học

Một ô KPI hiển thị `470 EUR` chưa phải là một kết quả có thể nghiệm thu. Cần biết đó là số tiền nào, của công ty nào, lấy theo ngày nào, thuộc khoảng thời gian nào, được đọc bằng quyền của ai và dữ liệu đã cập nhật đến đâu. Hai ô cùng tên có thể đều tính đúng nhưng trả lời hai câu hỏi khác nhau.

Bài thuộc chương **KPI và Fiori** của SAP Data Analytics, tập trung vào ý nghĩa con số trong ứng dụng phân tích SAP. Nguồn có thể là truy vấn CDS; nếu số liệu tiếp tục đi qua Datasphere, BW/4HANA, Business Data Cloud hoặc SAP Analytics Cloud, hợp đồng ngữ nghĩa vẫn phải được giữ và đối chiếu. Bài không giả định các công cụ đó dùng chung một màn hình cấu hình KPI.

### Phạm vi sản phẩm cần nhận diện

Trong SAP S/4HANA có ứng dụng **Manage KPIs and Reports**; tài liệu tạo KPI mô tả các thành phần như nguồn dữ liệu, `Value Measure`, bộ lọc và cách biểu diễn giá trị. Tên trường và khả năng hỗ trợ phụ thuộc phiên bản, loại báo cáo và nguồn được chọn. Tra cứu đúng tài liệu của hệ thống trước khi thao tác. [SAP Help: Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?version=2608.500).

Một số tài liệu Smart Business dùng đối tượng **evaluation** để gắn tham số, bộ lọc và mục tiêu vào KPI. Không suy ra mọi ứng dụng Fiori đều bắt buộc có đối tượng evaluation riêng. Trong bài, “cấu hình đánh giá KPI” là khái niệm nghiệp vụ, chỉ được ánh xạ sang đối tượng kỹ thuật thực tế sau khi xác định sản phẩm. [SAP Help: Create Evaluation](https://help.sap.com/docs/smart-business-service/smart-business-service-modeler-apps/create-evaluation).

**Điều kiện thực hành:** có quyền đọc một nguồn phân tích đã được công bố, biết khóa dòng nghiệp vụ, có bộ dữ liệu kiểm thử và quyền cấu hình trong môi trường thử nghiệm. Không cần thay đổi hệ thống sản xuất để thực hiện các phép đối chiếu trong bài.

## 2. Con số KPI là kết quả của một hợp đồng ngữ nghĩa

### 2.1. Không định nghĩa KPI chỉ bằng tên measure

Xét câu hỏi: “Giá trị chứng từ bán hàng đã ghi nhận của công ty 1000 từ đầu tháng đến hôm nay là bao nhiêu EUR?”. Hợp đồng phải làm rõ:

| Thành phần | Câu hỏi bắt buộc trả lời | Ví dụ trong bài |
|---|---|---|
| Sự kiện nghiệp vụ | Sự kiện nào tạo hoặc giảm giá trị? | Chứng từ được ghi nhận, dòng điều chỉnh giảm có dấu âm |
| Mức hạt | Một dòng nguồn đại diện cho gì? | Một dòng chứng từ, khóa `CompanyCode + Document + Item` |
| Measure | Lấy giá trị nào, trước hay sau thuế? | `SignedNetAmount`, giá trị thuần có dấu |
| Tổng hợp | Cộng, lấy cuối kỳ hay tính lại tỷ lệ? | Tổng các dòng hợp lệ |
| Phạm vi tổ chức | Công ty, đơn vị bán hàng nào? | `CompanyCode = 1000` |
| Trạng thái | Bao gồm nháp, hủy, đã ghi nhận thế nào? | Chỉ `POSTED`; không tự xóa dòng âm |
| Trục thời gian | Ngày chứng từ, ghi sổ hay giao hàng? | `PostingDate` |
| Khoảng thời gian | Biên đầu và biên cuối là gì? | 01–17/12/2026, bao gồm hai ngày |
| Tiền tệ | Giá trị đã cùng tiền tệ chưa? | Tất cả dòng bài tập đều là EUR |
| Quyền đọc | Ai được phép thấy tập dữ liệu? | Người thử nghiệm được đọc công ty 1000 |
| Độ mới | Nguồn hoặc snapshot cập nhật tới đâu? | Snapshot lúc 08:30 ngày 17/12/2026 |

Khóa tài liệu phải lấy từ mô hình thực tế. Ví dụ khóa chứng từ kế toán có thể cần thêm năm tài chính hoặc ledger; không dùng khóa ba thành phần trên cho mọi đối tượng SAP.

Có thể viết ngắn gọn mô hình tư duy:

```text
Tập dòng hợp lệ = dữ liệu tại mốc cập nhật
                 ∩ điều kiện nghiệp vụ
                 ∩ bộ lọc có hiệu lực
                 ∩ phạm vi thời gian đã phân giải
                 ∩ dữ liệu được phép đọc

Giá trị KPI = phép tổng hợp hoặc công thức của measure trên tập dòng hợp lệ
Giá trị hiển thị = định dạng(giá trị KPI, đơn vị, tỷ lệ rút gọn, số lẻ)
```

Đây là mô hình kiểm chứng, không khẳng định thứ tự xử lý nội bộ của mọi analytical engine. Đặc biệt, tham số có thể thay đổi phép tính bên trong nguồn trước khi có tập dòng để lọc; không thể luôn thay tham số bằng một điều kiện ngoài cùng.

### 2.2. Tách giá trị, đơn vị và cách hiển thị

`470`, `470.00 EUR` và `0.47k EUR` có thể là ba cách biểu diễn cùng một giá trị. Đổi định dạng không phải đổi tiền tệ và không phải đổi phép tổng hợp.

Khi kiểm thử, giữ ba lớp bằng chứng riêng:

- **Giá trị gốc:** số trả về trước khi làm tròn giao diện, chẳng hạn `470.00`.
- **Ngữ nghĩa đơn vị:** EUR, USD, kg, chiếc hoặc tỷ lệ không thứ nguyên.
- **Biểu diễn:** dấu phân cách theo ngôn ngữ, số chữ số thập phân, hậu tố nghìn/triệu.

Tài liệu Manage KPIs and Reports phân biệt `Scaling Factor` với `Decimal Precision`; tiền tệ có thể quyết định số lẻ hiển thị. Không lấy một ảnh ô KPI đã rút gọn làm bằng chứng duy nhất để đối soát. [SAP Help: Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?version=2608.500).

## 3. Chọn measure và phép tổng hợp trước khi chọn bộ lọc

### 3.1. Ba dạng giá trị dễ bị nhầm

| Dạng KPI | Cách đặt câu hỏi | Quy tắc cần chốt |
|---|---|---|
| Phát sinh trong kỳ | Doanh số ghi nhận từ ngày A đến B | Cộng phát sinh có dấu trong khoảng |
| Số dư tại ngày | Công nợ còn mở tại ngày D | Xác định trạng thái tại D, không cộng số dư mỗi ngày |
| Tỷ lệ | Tỷ lệ giao đúng hạn trong kỳ | Tổng tử số chia tổng mẫu số trong cùng phạm vi |

Ví dụ độc lập về tỷ lệ: ngày thứ nhất có 1/2 đơn đúng hạn; ngày thứ hai có 9/10 đơn đúng hạn. Tỷ lệ cả kỳ là `(1 + 9) / (2 + 10) = 83,33%`, không phải trung bình `(50% + 90%) / 2 = 70%`.

Cần kiểm tra phép tính ở lớp truy vấn. Annotation tổng hợp của CDS và khả năng analytical engine phải phù hợp phiên bản; một trường số không tự động trở thành measure đúng nghĩa. Với công thức tỷ lệ, phải xác minh toán hạng được tổng hợp ở mức nào trước khi chia. [SAP Help: Aggregation Annotations](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/5e5d319bd1a74552b99a36dfc739f74d.html?version=202110.002).

### 3.2. Kiểm tra mức hạt và dấu

Trước khi cấu hình ô KPI:

1. Lấy một chứng từ có nhiều dòng và kiểm tra tổng các dòng với tổng chứng từ.
2. Xác minh không cộng đồng thời dòng chi tiết và dòng tổng đã tính sẵn.
3. Kiểm tra join sang bảng mô tả, đối tác hoặc phân loại có nhân bản dòng hay không.
4. Xác minh credit memo, trả hàng hoặc điều chỉnh giảm đang có dấu gì trong measure.
5. Kiểm tra số lượng dòng, khóa dòng và số tiền trước lẫn sau join.

Nếu một dòng 200 EUR được join thành hai dòng vì có hai nhãn phân loại, tổng bị tăng thêm 200 EUR. Chọn `SUM(DISTINCT Amount)` không phải cách sửa: hai dòng nghiệp vụ khác nhau hoàn toàn có thể cùng giá trị 200 EUR. Phải sửa mức hạt hoặc quan hệ join.

### 3.3. Cấu hình tiền tệ là một quyết định tính toán

Hai dòng `100 EUR` và `100 USD` không tạo thành `200 EUR`. Trong một ca học tập độc lập, nếu quy định `1 USD = 0,90 EUR`, tổng sau chuyển đổi là `190 EUR`. Cần ghi rõ tỷ giá, ngày tỷ giá và chính sách làm tròn; không áp dụng tỷ giá minh họa này cho nghiệp vụ thực.

Chuyển đổi tiền tệ CDS có các đầu vào như tiền tệ nguồn, tiền tệ đích, ngày tỷ giá và loại tỷ giá. Vì thế, đổi nhãn đơn vị trên giao diện không thay cho chuyển đổi số tiền ở nguồn. [SAP Help: CDS View Entity, Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions).

Nếu chuyển đổi thất bại và trả về `null`, cần phát hiện số dòng hoặc số tiền chưa được chuyển đổi. Không để tổng các dòng còn lại được trình bày như tổng đầy đủ mà không có cảnh báo chất lượng dữ liệu.

## 4. Tham số, bộ lọc và quyền truy cập là ba việc khác nhau

### 4.1. Phân loại từng đầu vào

| Loại | Tác động có thể có | Cách kiểm chứng |
|---|---|---|
| Tham số nguồn | Thay đổi cách truy vấn tính dữ liệu, ví dụ ngày chốt hoặc tiền tệ đích | Đọc định nghĩa đầu vào và chạy cùng nguồn với hai giá trị |
| Bộ lọc dimension | Thu hẹp dòng hoặc nhóm dữ liệu, ví dụ công ty | So sánh khóa dòng được chọn và bị loại |
| Measure bị hạn chế | Một measure chỉ xét một phạm vi riêng trong truy vấn | Kiểm tra định nghĩa measure, không chỉ thanh bộ lọc |
| Giá trị mặc định | Điền giá trị khi mở ứng dụng trong một ngữ cảnh nhất định | Mở mới, mở từ liên kết và tải variant để so sánh |
| Variant/cá nhân hóa | Khôi phục lựa chọn đã lưu | Kiểm tra giá trị thực sau khôi phục |
| Quyền dữ liệu | Giới hạn tập dữ liệu người dùng được đọc | Chạy bằng tài khoản thử nghiệm có quyền đã biết |

Tên `P_KeyDate` thường gợi ý một tham số ngày, nhưng tên không chứng minh cách dùng. Một ngày có thể quyết định khoản nào còn mở, cách chia tuổi nợ hoặc ngày tỷ giá; phải đọc ngữ nghĩa của đúng nguồn.

Tài liệu cấu hình Aging Analysis mô tả tham số ngày chốt liên quan tới việc so sánh ngày đến hạn, cho thấy nó không đơn thuần là bộ lọc “ngày ghi sổ bằng ngày chốt”. Đây là ví dụ theo nội dung ứng dụng cụ thể, không phải quy tắc cho mọi KPI tài chính. [SAP Help: Configuration Settings, Aging Analysis](https://help.sap.com/saphelp_ssb/helpdata/en/ce/eca85349552009e10000000a441470/content.htm?no_cache=true).

### 4.2. Viết điều kiện lọc đủ rõ để người khác tái hiện

Một lựa chọn gồm nhiều giá trị phải nêu quan hệ logic:

```text
(CompanyCode = '1000' OR CompanyCode = '2000')
AND Status = 'POSTED'
AND PostingDate >= '2026-12-01'
AND PostingDate <  '2026-12-18'
AND NOT SalesOrganization = 'X999'
```

Ví dụ này diễn đạt hợp đồng mong muốn, không phải cú pháp dán trực tiếp vào mọi dịch vụ SAP. Với bộ lọc có cả bao gồm và loại trừ, ghi riêng từng tập và kiểm tra dòng ở điểm giao nhau. Không suy ra quan hệ AND/OR chỉ từ hình thức các token trên màn hình.

Phân biệt ba tình huống:

- **Không truyền điều kiện:** nguồn có thể trả phạm vi rộng hoặc áp dụng quy tắc mặc định của nó.
- **Truyền giá trị rỗng:** có thể mang nghĩa tìm mã trống hoặc bị từ chối, tùy kiểu dữ liệu và dịch vụ.
- **Truyền điều kiện không khớp dòng nào:** có tập kết quả rỗng, khác với truy vấn lỗi.

Không quy ước cả ba là “tất cả”. Với trường bắt buộc, hành vi để trống phải được nghiệm thu riêng.

### 4.3. Không bịa một thứ tự ưu tiên chung cho mọi ứng dụng

Các ngữ cảnh như mặc định, variant, URL, bộ lọc báo cáo và điều hướng có thể tương tác khác nhau theo ứng dụng. Có nơi giá trị mới thay giá trị cũ; có nơi phạm vi bị giao nhau; có trường không cho người dùng thay đổi.

Cách làm an toàn là lập bảng quan sát:

| Điểm vào ứng dụng | Giá trị đã cấu hình | Giá trị thấy sau khi mở | Điều kiện thực gửi/áp dụng | Kết quả |
|---|---|---|---|---|
| Mở mới từ launchpad | Công ty 1000 | Ghi nhận thực tế | Ghi nhận thực tế | Đối chiếu tổng |
| Mở bằng variant cá nhân | Công ty 2000 | Ghi nhận thực tế | Ghi nhận thực tế | Đối chiếu quyền |
| Đi từ KPI sang chi tiết | Tháng hiện tại | Ghi nhận thực tế | Ghi nhận biên ngày | Đối chiếu dòng |
| Mở lại liên kết cũ | Có ngữ cảnh đã lưu | Ghi nhận thực tế | Kiểm tra ngày cố định/tương đối | Đối chiếu thời gian |

Đây là thiết kế kiểm thử, không khẳng định ô KPI trên launchpad tự động chịu mọi bộ lọc của trang báo cáo. Phải xác minh từng điểm vào.

### 4.4. Bộ lọc ẩn không phải hàng rào bảo mật

Ẩn công ty 2000 khỏi giao diện không đủ để cấm đọc công ty 2000. Quyền phải được thực thi ở lớp dữ liệu hoặc dịch vụ thích hợp. Với ABAP CDS, access control có thể giới hạn dữ liệu trả về; cũng không được mặc định quy tắc DCL của một nguồn con tự động bảo vệ mọi view bọc bên ngoài. [SAP Help: Access Control, ABAP Data Models](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept).

Khi một người thấy tổng nhỏ hơn quản trị viên, trước hết so sánh phạm vi được phép đọc. Không bỏ kiểm tra quyền hoặc mở rộng quyền chỉ để làm hai con số bằng nhau.

## 5. Ngữ cảnh thời gian: phải có nhiều hơn nhãn “tháng này”

### 5.1. Sáu khái niệm thời gian cần tách

1. **Ngày nghiệp vụ:** ngày ghi sổ, ngày chứng từ, ngày giao hàng hoặc ngày đến hạn.
2. **Ngày tham chiếu:** ngày dùng để phân giải “hôm nay”, “tháng này”, “năm đến nay”.
3. **Khoảng được chọn:** hai biên ngày cụ thể sau khi phân giải.
4. **Ngày chốt/key date:** ngày để xác định trạng thái hoặc số dư tại thời điểm đó.
5. **Thời điểm cập nhật dữ liệu:** mốc dữ liệu đã vào nguồn phân tích hoặc snapshot.
6. **Thời điểm xem:** lúc người dùng mở hoặc làm mới giao diện.

Một KPI có thể được xem lúc 09:00, dùng ngày tham chiếu 17/12, lọc ngày ghi sổ 01–17/12, nhưng dữ liệu chỉ cập nhật tới 08:30. Không được gọi đó là dữ liệu đầy đủ đến 09:00 nếu chưa có bằng chứng.

### 5.2. Khoảng cố định và khoảng tương đối

| Lựa chọn | Sau khi đổi ngày hệ thống/ngày tham chiếu | Dùng khi |
|---|---|---|
| 01/12/2026–17/12/2026 | Hai biên vẫn giữ nguyên | Tái hiện một lần đối chiếu |
| Tháng này đến hôm nay | Hai biên phụ thuộc ngày tham chiếu | Theo dõi vận hành trong tháng |
| Tháng trước | Đổi theo tháng của ngày tham chiếu | Xem một tháng lịch đã kết thúc |
| Bảy ngày đã hoàn tất | Cần quy định có bỏ ngày hiện tại không | So sánh dữ liệu đủ ngày |

SAP Fiori elements có các toán tử ngày ngữ nghĩa, nhưng cấu hình khác nhau giữa OData V2 và V4, phụ thuộc kiểu trường và metadata. Không sao chép một thuộc tính manifest giữa hai loại ứng dụng mà chưa kiểm tra. [SAP Help: Enabling Semantic Operators in the Filter Bar](https://help.sap.com/docs/SAPUI5/538009aec85e4e99b31f4d2de2443abe/fef65d03d01a4b2baca28983a5449cf7.html?version=1.108).

Với mỗi lựa chọn tương đối, lưu cả **biểu thức** và **hai biên đã phân giải** trong bằng chứng. Ví dụ:

```text
Biểu thức nghiệp vụ: tháng hiện tại đến hết ngày tham chiếu
Ngày tham chiếu:      2026-12-17
Lịch:                 lịch Gregory, tháng lịch
Biên ngày:            2026-12-01 đến 2026-12-17, bao gồm hai đầu
Điều kiện tương đương: PostingDate >= 2026-12-01 AND PostingDate < 2026-12-18
```

Không coi chuỗi mô tả trên là tên toán tử chuẩn của mọi phiên bản SAP. Chọn toán tử mà ứng dụng thực tế hỗ trợ, rồi đọc biên kết quả để xác nhận.

### 5.3. Ngày không có giờ và timestamp không được xử lý như nhau

Với trường ngày thuần túy, kiểm thử các ngày biên; không tự thêm chuyển đổi múi giờ vào một ngày ghi sổ không mang giờ.

Với timestamp, phải xác định múi giờ nghiệp vụ và quy tắc chuyển sang UTC. Chẳng hạn ngày 17/12/2026 tại UTC+07:00 tương ứng khoảng:

```text
Từ:  2026-12-16T17:00:00Z, bao gồm
Đến: 2026-12-17T17:00:00Z, không bao gồm
```

Dùng khoảng nửa mở giúp tránh phụ thuộc độ chính xác giây hoặc phần thập phân tại cuối ngày. Ví dụ `23:59:59` có thể bỏ sót bản ghi `23:59:59.500`. Các múi giờ có đổi giờ mùa hè cần kiểm thử ngày chuyển đổi riêng; không giả định mọi ngày luôn dài 24 giờ.

### 5.4. Tháng lịch không mặc nhiên là kỳ tài chính

Nếu năm tài chính bắt đầu tháng 4, “quý 1 năm tài chính” không phải tháng 1–3. Nếu dùng lịch 4-4-5 hoặc có kỳ đặc biệt, không suy từ khoảng ngày của tháng lịch sang số kỳ tài chính.

Hợp đồng cho KPI theo kỳ tài chính cần thêm fiscal year variant, fiscal year, fiscal period và quy tắc đối với kỳ đặc biệt. Tài liệu Fiori elements cũng lưu ý kiểm tra khoảng mà toán tử thực sự phân giải; không dùng toán tử quý mặc định cho lịch khác mà chưa xác nhận. [SAP Help: Enabling Semantic Operators in the Filter Bar](https://help.sap.com/docs/SAPUI5/538009aec85e4e99b31f4d2de2443abe/fef65d03d01a4b2baca28983a5449cf7.html?version=1.108).

### 5.5. So sánh thời gian phải cùng cơ sở

Không so sánh tháng đang chạy 17 ngày với cả tháng trước rồi gọi kết quả là tăng trưởng cùng kỳ. Các lựa chọn hợp lệ phải được đặt tên đúng, ví dụ:

- 01–17/12 so với 01–17/11: so cùng số ngày lịch, nếu đó là định nghĩa đã duyệt.
- Tháng 12 lũy kế so với toàn tháng 11: được phép hiển thị nếu nhãn nói rõ hai phạm vi khác nhau.
- Số ngày làm việc đã qua so với cùng số ngày làm việc: cần lịch làm việc và quy tắc ngày nghỉ.

Phải chốt cách xử lý mẫu số bằng 0. Không tự biến trường hợp không tính được tỷ lệ thành `0%` hoặc một màu đánh giá tích cực.

## 6. Quy trình cấu hình và kiểm chứng một KPI

```mermaid
flowchart TD
    A["Chốt câu hỏi và measure"] --> B["Xác nhận mức hạt cùng phép tổng hợp"]
    B --> C["Phân loại tham số và bộ lọc"]
    C --> D["Phân giải biên thời gian"]
    D --> E["Chạy nguồn với cùng quyền và mốc dữ liệu"]
    E --> F["Cấu hình KPI trong môi trường thử nghiệm"]
    F --> G["Đối chiếu giá trị gốc và dòng chi tiết"]
    G --> H["Kiểm thử đổi ngày, variant và điều hướng"]
    H --> I["Lưu bằng chứng và nghiệm thu"]
```

### Bước 1: Lập phiếu ngữ nghĩa

Ghi một câu mô tả mà người nghiệp vụ đọc được, rồi bổ sung measure, khóa dòng, quy tắc dấu, trục ngày, đơn vị và phạm vi quyền. Chưa chọn màu hay ngưỡng khi chưa xác nhận giá trị đúng.

### Bước 2: Kiểm tra nguồn bằng tập mẫu nhỏ

Chọn vài chứng từ có ngày biên và dòng giảm giá trị. Chạy truy vấn hoặc chức năng xem dữ liệu được phép dùng trong hệ thống. Ghi giá trị chưa rút gọn và khóa dòng; nếu không có quyền xem chứng từ chi tiết, nhờ người có thẩm quyền cung cấp bằng chứng tổng hợp phù hợp, không tự vượt quyền.

### Bước 3: Ánh xạ vào công cụ thực tế

Xác định nguồn, measure chính, các đầu vào bắt buộc và trường lọc được hỗ trợ. Điền các giá trị của phiếu vào khu vực tương ứng. Nếu công cụ không thể biểu diễn phạm vi yêu cầu, dừng tại điểm đó để điều chỉnh thiết kế; không chọn một trường gần nghĩa chỉ vì giao diện cho phép.

Đối với ngày tương đối, thử trước ở màn hình hỗ trợ toán tử đó. Nếu KPI tile và báo cáo chi tiết dùng hai cơ chế ngày khác nhau, kiểm chứng từng cơ chế; không suy ra khả năng hỗ trợ từ tên chung Fiori.

### Bước 4: Chốt giá trị mặc định và trường được thay đổi

Chia đầu vào thành ba nhóm: cố định theo định nghĩa, mặc định nhưng người dùng được đổi, và bắt buộc nhập. Khi người dùng đổi phạm vi tổ chức hoặc thời gian, tiêu đề phụ/ngữ cảnh phải giúp họ nhận ra đang xem một kết quả khác.

### Bước 5: Kiểm thử giá trị và điều hướng

Đối chiếu giá trị gốc trước, sau đó kiểm tra định dạng. Mở báo cáo chi tiết từ KPI; kiểm tra nguồn và điều kiện thực tế ở đích, kể cả trường bị ẩn. Trong luồng Fiori elements được tài liệu mô tả, điều hướng với ngày ngữ nghĩa có thể truyền giá trị ngày đã phân giải. Vì vậy, phải kiểm thử một liên kết cũ sau khi sang ngày mới thay vì giả định đích luôn tính lại “hôm nay”. [SAP Help: Enabling Semantic Operators in the Filter Bar](https://help.sap.com/docs/SAPUI5/538009aec85e4e99b31f4d2de2443abe/fef65d03d01a4b2baca28983a5449cf7.html?version=1.108).

### Bước 6: Ghi bằng chứng cho một lần chạy

Phiếu sau là cấu trúc tài liệu thực hành, **không phải schema cấu hình hoặc API SAP**:

```yaml
kpi_semantic_record:
  label: Gia tri chung tu da ghi nhan MTD - Cong ty 1000
  measure: SignedNetAmount
  grain: CompanyCode_Document_Item
  aggregation: SUM
  business_filters:
    CompanyCode: "1000"
    Status: POSTED
  date_field: PostingDate
  time_expression: Current_calendar_month_to_reference_date
  reference_date: "2026-12-17"
  resolved_from_inclusive: "2026-12-01"
  resolved_to_exclusive: "2026-12-18"
  calendar: Gregorian
  currency: EUR
  conversion: Not_needed_for_this_fixture
  snapshot_cutoff: "2026-12-17T08:30:00+07:00"
  test_identity: Tester_1000
  expected_raw_value: "470.00"
  expected_included_rows: [R02, R03, R04, R05, R06]
```

Trong môi trường thật, bổ sung ID kỹ thuật nguồn, phiên bản cấu hình, nơi lưu bằng chứng và thông tin về quyền thử nghiệm. Không chép token truy cập hoặc dữ liệu nhạy cảm vào phiếu.

## 7. Ví dụ hoàn chỉnh: cùng một measure, nhiều con số đúng hoặc sai

### 7.1. Dữ kiện chung

Toàn bộ dữ liệu dưới đây là dữ liệu giả lập phục vụ học tập, không đại diện một CDS view chuẩn SAP. Mỗi dòng là một dòng chứng từ duy nhất; không có join nhân bản. `SignedNetAmount` đã cùng đơn vị EUR; dòng âm là điều chỉnh giảm hợp lệ.

Ngày tham chiếu là **17/12/2026** theo lịch Gregory. Người dùng mở báo cáo lúc **09:00 UTC+07:00**. Nguồn bài tập là snapshot chốt lúc **08:30 UTC+07:00** cùng ngày. Cột “Có trong snapshot” là sự thật về snapshot, không được suy lại từ ngày ghi sổ. R10 chỉ đến nguồn lúc 08:50 nên chưa có ở snapshot 08:30.

| Dòng | Công ty | PostingDate | DocumentDate | Trạng thái | SignedNetAmount EUR | Có trong snapshot 08:30 |
|---|---|---|---|---|---:|---|
| R01 | 1000 | 2026-11-30 | 2026-11-29 | POSTED | 120 | Có |
| R02 | 1000 | 2026-12-01 | 2026-11-30 | POSTED | 100 | Có |
| R03 | 1000 | 2026-12-10 | 2026-12-10 | POSTED | 200 | Có |
| R04 | 1000 | 2026-12-15 | 2026-12-15 | POSTED | -30 | Có |
| R05 | 1000 | 2026-12-16 | 2026-12-16 | POSTED | 150 | Có |
| R06 | 1000 | 2026-12-17 | 2026-12-16 | POSTED | 50 | Có |
| R07 | 2000 | 2026-12-10 | 2026-12-10 | POSTED | 300 | Có |
| R08 | 1000 | 2026-12-10 | 2026-12-10 | DRAFT | 80 | Có |
| R09 | 1000 | 2026-12-18 | 2026-12-16 | POSTED | 60 | Có |
| R10 | 1000 | 2026-12-16 | 2026-12-16 | POSTED | 40 | Không |
| R11 | 1000 | 2026-11-10 | 2026-11-10 | POSTED | 250 | Có |

R09 có ngày ghi sổ sau ngày tham chiếu nhưng đã có trong tập dữ liệu giả lập. Mục đích là kiểm tra bộ lọc ngày, không khẳng định mọi loại chứng từ SAP đều cho phép ghi nhận ngày tương lai theo cùng cách.

**Định nghĩa chuẩn:** tổng `SignedNetAmount` của công ty 1000, trạng thái POSTED, theo PostingDate từ đầu tháng đến hết ngày tham chiếu, trên snapshot 08:30. Người thử nghiệm đủ quyền với toàn bộ các dòng công ty 1000 trong bảng.

### 7.2. Tự xác định tập dòng trước khi tính

Với định nghĩa chuẩn:

- R01 và R11 nằm ngoài tháng 12.
- R07 sai công ty.
- R08 sai trạng thái.
- R09 nằm sau ngày tham chiếu.
- R10 chưa có trong snapshot.
- Còn R02, R03, R04, R05 và R06.

Do đó:

```text
KPI chuẩn = 100 + 200 - 30 + 150 + 50 = 470 EUR
```

Không bỏ R04 vì số âm; làm vậy sẽ trả `500 EUR` và sai quy tắc giá trị thuần có dấu. Cũng không cộng R10 chỉ vì ngày ghi sổ của nó nằm trong khoảng: con số cần tái hiện phải dựa trên snapshot đã chỉ định.

### 7.3. Ma trận thay đổi một điều kiện

Mỗi dòng sau là **một ca độc lập so với cấu hình chuẩn**, trừ khi nói rõ điều khác. Không cộng dồn các thay đổi.

| Ca | Chỉ thay đổi | Kết quả EUR | Diễn giải |
|---|---|---:|---|
| T01 | Không thay đổi | 470 | Năm dòng chuẩn |
| T02 | Biên cuối chỉ tới hết 16/12 | 420 | Loại R06 |
| T03 | Chỉ ngày 16/12 | 150 | Chỉ R05 trong snapshot cũ |
| T04 | Bỏ lọc công ty, người thử nghiệm có quyền cả hai công ty | 770 | Thêm R07 |
| T05 | Bỏ lọc trạng thái | 550 | Thêm R08 |
| T06 | Dùng DocumentDate thay PostingDate, vẫn 01–17/12 | 430 | Loại R02, thêm R09 |
| T07 | Snapshot mới có thêm R10, mọi điều kiện khác giữ nguyên | 510 | Tăng 40 do dữ liệu đến muộn |
| T08 | Ngày tham chiếu 18/12, vẫn dùng snapshot 08:30 ngày 17/12 | 530 | Khoảng tương đối mở rộng, thêm R09 |
| T09 | Giữ khoảng cố định 01–17/12, chỉ đổi ngày xem thành 18/12 | 470 | Với cùng snapshot, khoảng không tự trượt |
| T10 | Bỏ các dòng âm | 500 | Kết quả sai so với hợp đồng chuẩn |

Nếu T04 chạy bằng tài khoản chỉ được đọc công ty 1000, không được kỳ vọng 770. Kết quả cần được đối chiếu với quyền thực sự của tài khoản, không chỉ với bộ lọc nhìn thấy.

T08 chủ động giữ snapshot cũ để cô lập ảnh hưởng của ngày tham chiếu. Nếu vừa đổi ngày sang 18/12 vừa thay snapshot để có R10, kết quả sẽ là `570 EUR`; đó là một ca khác với hai thay đổi đã khai báo.

### 7.4. Đối chiếu xu hướng

Trên cùng snapshot:

- 01–17/11 của công ty 1000, trạng thái POSTED, theo PostingDate: chỉ R11, bằng `250 EUR`.
- Toàn tháng 11 cùng điều kiện: R01 + R11, bằng `370 EUR`.
- 01–17/12: bằng `470 EUR`.

Nếu chọn so cùng ngày lịch:

```text
Tăng trưởng cùng phạm vi ngày = (470 - 250) / 250 × 100 = 88%
```

Nếu dùng cả tháng trước, phép tính là `(470 - 370) / 370 × 100 ≈ 27,03%`. Phép chia không sai, nhưng nhãn “tăng trưởng cùng kỳ 01–17” sẽ sai. Không lấy tính đúng số học thay cho tính đúng nghiệp vụ.

### 7.5. Ca độc lập về ngày chốt công nợ

Giả sử một hóa đơn 100 EUR được ghi sổ ngày 01/12, đến hạn 10/12 và thanh toán ngày 18/12; không có điều chỉnh khác. Theo định nghĩa học tập “quá hạn tại ngày D” là đã đến hạn trước D và chưa được thanh toán tại D:

- Tại ngày chốt 17/12: quá hạn `100 EUR`.
- Tại ngày chốt 19/12: quá hạn `0 EUR`.

Chỉ lọc PostingDate trong tháng 12 không đủ để tạo hai kết quả này. Nguồn phải thể hiện trạng thái còn mở tại ngày chốt theo quy tắc của nó. Ca này độc lập với bảng R01–R11, không cộng 100 vào KPI bán hàng.

### 7.6. Sản phẩm bàn giao và quyết định thiết kế

Từ câu hỏi của bộ phận vận hành ở mục 2, áp dụng phiếu ngữ nghĩa mục 6 cho snapshot R01–R11, tính tập dòng ở mục 7.2 rồi đối chiếu tile với báo cáo đích. **Sản phẩm đầu ra** là hồ sơ nghiệm thu sau; đây là kết quả tính trên fixture giả lập, **không phải tuyên bố đã chạy một tenant SAP**. Khi thực hành trên hệ thống, người học phải bổ sung ID nguồn và bằng chứng quan sát thực tế trước khi chấp nhận cấu hình.

| Thành phần bàn giao | Nội dung hoàn chỉnh cho fixture |
|---|---|
| Tên KPI | Giá trị chứng từ đã ghi nhận MTD — Công ty 1000 |
| Nguồn và mức hạt | Fixture R01–R11; một dòng chứng từ duy nhất mỗi R-ID; không join nhân bản |
| Định nghĩa giá trị | `SUM(SignedNetAmount)` với `CompanyCode=1000`, `Status=POSTED`, tiền tệ EUR đã thống nhất |
| Ngữ cảnh thời gian | PostingDate; tháng lịch Gregory đến ngày tham chiếu 17/12/2026; khoảng `[2026-12-01, 2026-12-18)` |
| Danh tính và mốc dữ liệu | Tester_1000 đủ quyền các dòng công ty 1000; snapshot 08:30 UTC+07:00 ngày 17/12/2026 |
| Đối chiếu chi tiết | R02=100, R03=200, R04=-30, R05=150, R06=50 EUR; 5 dòng, tổng 470.00 EUR |
| Nội dung tile | Giá trị gốc 470.00 EUR; nếu rút gọn thành 0.47k EUR vẫn giữ đơn vị; nhãn phụ nêu công ty, trục ngày, khoảng ngày và mốc snapshot |
| Điều hướng | Đích phải dùng cùng nguồn/measure, PostingDate, công ty, trạng thái, biên ngày, snapshot và phạm vi quyền; không chỉ truyền nhãn “tháng 12” |
| Bộ kiểm thử hồi quy | T01–T10 chạy độc lập theo mục 7.3, so cả tập dòng và tổng; xu hướng 01–17/11 là 250 EUR, so với 470 EUR cho 88% |
| Điều kiện chấp nhận | Trên cùng ngữ cảnh, tile có giá trị gốc 470.00 và chi tiết đúng 5 R-ID; các ca thay đổi cho đúng kết quả đã công bố; không có dòng vượt quyền |

Ba lựa chọn thiết kế bảo vệ khả năng tái hiện:

1. **Giữ dấu và mức hạt ở nguồn:** R04 làm giảm 30 EUR nên kết quả phản ánh giá trị thuần, không biến trả hàng thành tăng trưởng; kiểm tra R-ID ngăn tổng đúng tình cờ do dòng thiếu bù dòng trùng.
2. **Lưu biểu thức lẫn biên ngày:** “MTD” phục vụ vận hành, còn hai biên cụ thể cho phép tái hiện lần chạy cũ. Nhờ đó T08 thêm R09 khi đổi ngày tham chiếu, còn T09 không đổi khi chỉ đổi ngày xem của khoảng cố định.
3. **Tách ngày nghiệp vụ khỏi snapshot và quyền:** R10 có PostingDate hợp lệ nhưng chưa có trong nguồn lúc chốt; trong ma trận một thay đổi, nó chỉ được cộng ở T07 khi thay snapshot. Bỏ lọc công ty cũng không được tạo quyền đọc R07 cho Tester_1000.

**Nhánh ngoại lệ đầu-cuối:** nếu tile là 470 nhưng báo cáo đích là 430 vì dùng DocumentDate, hồ sơ bị đánh trượt: đích loại R02 và thêm R09. Sửa ánh xạ về PostingDate rồi chạy lại cùng snapshot/quyền; chỉ chấp nhận khi tập R02–R06 và tổng 470 cùng khớp. Nếu đích không hỗ trợ trục ngày đó, chưa phê duyệt đường điều hướng; không “sửa” bằng cách đổi nhãn hoặc nới quyền. Nếu chưa có dữ liệu hay truy vấn lỗi, phân loại trạng thái theo mục 8.2 thay vì lưu 0 vào hồ sơ như một lần đối chiếu thành công.

## 8. Chẩn đoán chênh lệch theo thứ tự ít gây nhầm nhất

### 8.1. Khi ô KPI khác bảng chi tiết

Đi theo chuỗi sau, không sửa số liệu nguồn ngay:

1. **Nguồn và measure:** hai nơi có cùng truy vấn, cùng phiên bản và cùng định nghĩa giá trị không?
2. **Tham số:** ngày chốt, tiền tệ đích hoặc biến đầu vào có giống nhau không?
3. **Bộ lọc thực tế:** kiểm tra cả trường không hiển thị, variant và ngữ cảnh điều hướng.
4. **Biên thời gian:** cùng trường ngày, cùng lịch và cùng biên đã phân giải chưa?
5. **Người đọc:** có cùng danh tính hoặc cùng phạm vi quyền dữ liệu không?
6. **Mốc dữ liệu:** ô KPI, trang chi tiết và bản xuất có dùng cùng trạng thái nguồn không?
7. **Mức hạt:** dữ liệu chi tiết có dòng tổng, dòng trùng hoặc nhóm bị ẩn không?
8. **Biểu diễn:** khác biệt chỉ do làm tròn, rút gọn hoặc dấu phân cách không?

Đặc biệt, bảng chỉ tải một phần dòng hoặc chỉ xuất các dòng đang tải không phải tổng thể đối soát. Cần tổng do truy vấn tính hoặc bản chi tiết đủ phạm vi, không cộng thủ công một trang rồi kết luận KPI sai.

### 8.2. Không gộp “0”, “không có dữ liệu” và “lỗi”

Thiết kế cần phân biệt:

- **Tổng đúng bằng 0:** có thể có các dòng bù trừ, ví dụ +100 và -100.
- **Tập dòng rỗng:** không có dòng nào khớp; cách biểu diễn phụ thuộc ứng dụng và hợp đồng.
- **Không đủ dữ liệu:** một phần nguồn chưa cập nhật hoặc thiếu chuyển đổi.
- **Không được phép đọc:** phản hồi có thể là từ chối hoặc không có dòng tùy thiết kế bảo mật.
- **Truy vấn lỗi:** lỗi dịch vụ, metadata hoặc tham số không hợp lệ.

Không buộc mọi trường hợp thành 0 để ô KPI “đẹp”. Nếu không thể phân biệt trên tile, cần cách mở chi tiết hoặc xem trạng thái phù hợp, không cung cấp thông tin vượt quyền cho người dùng.

## Lỗi thường gặp và cách sửa

Các giả thuyết dưới đây phải được xác minh bằng bằng chứng, không phải kết luận chỉ từ một con số chênh lệch.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể và bằng chứng nghiệm thu |
|---|---|---|
| Cùng nhãn “tháng 12” nên mặc định tile và chi tiết cùng phạm vi | Đích dùng DocumentDate thay PostingDate; trong fixture loại R02 nhưng thêm R09, tổng còn 430 | So khóa dòng và điều kiện thực; ánh xạ cả hai về PostingDate 01–17/12 rồi xác nhận 5 dòng, 470 EUR. Thiếu đúng 100 chỉ là đầu mối, chưa đủ kết luận. |
| Tổng tăng dù thanh lọc không đổi nên sửa cấu hình ngay | Snapshot có thể nhận dòng đến muộn hoặc biên ngày tương đối đã trượt; thay cấu hình làm mất bằng chứng | Lưu hai mốc dữ liệu và hai bộ biên, so phần thêm/bớt theo khóa; chạy độc lập T07 và T08 để tách tăng 40 do R10 khỏi tăng 60 do R09. |
| Bỏ kiểm tra quyền khi đổi sang công ty 2000 không có dòng | Giao giữa quyền và bộ lọc có thể rỗng; nới quyền chỉ để khớp số gây lộ dữ liệu | Kiểm tra ngữ cảnh hiệu lực bằng tài khoản được cấp quyền thử nghiệm phù hợp; giữ kiểm soát ở backend, chấp nhận kết quả theo đúng quyền, không hứa 770 cho Tester_1000. |
| Tổng gấp đôi ở vài chứng từ; dùng `SUM(DISTINCT Amount)` để chữa | Join một-nhiều hoặc cộng hai mức tổng hợp nhân dòng; DISTINCT số tiền có thể lại loại chứng từ hợp lệ bằng tiền nhau | Đếm và so khóa trước/sau join; sửa cardinality hoặc tổng hợp đúng mức hạt trước khi join, rồi kiểm tra tổng và khóa của chứng từ nhiều dòng. |
| Ngày đầu tháng bị thiếu; tự dịch PostingDate theo múi giờ | Sai biên/trục ngày hoặc coi ngày thuần túy là timestamp làm dịch ngày nghiệp vụ | Xem kiểu trường và giá trị gốc; với date dùng biên ngày, với timestamp dùng múi giờ đã chốt và khoảng nửa mở; chạy bản ghi đúng hai biên. |
| Sửa thanh lọc nhưng số trên tile không đổi; cho rằng bộ lọc đã áp dụng | Tile có thể không nhận bộ lọc đó, chưa thực thi lại, hoặc dùng cơ chế cập nhật khác; người xem tưởng đang xem phạm vi mới | Ghi điểm vào, điều kiện thực và lần làm mới; cấu hình đường truyền được ứng dụng hỗ trợ, rồi thử một bộ lọc có tập dòng kỳ vọng khác rõ ràng trước khi nghiệm thu. |
| Nguồn lỗi hoặc tập rỗng đều hiển thị 0 | Người dùng có thể hiểu lỗi dịch vụ thành không phát sinh nghiệp vụ | Tách trạng thái lỗi/rỗng/tổng 0 theo hợp đồng và khả năng giao diện; kiểm thử lỗi nguồn riêng với cặp dòng +100/-100, không lưu lỗi như một lần tính thành công. |
| Hai người mở một tile khác tổng nên ép dùng chung variant hoặc mở rộng quyền | Quyền, variant hoặc mặc định cá nhân có thể khác; làm bằng mọi cách để tổng bằng nhau che mất ngữ cảnh | Cố định nguồn, biên và snapshot; ghi variant/đầu vào hiệu lực cho từng danh tính, đối chiếu với phần dữ liệu họ được phép đọc thay vì tổng của quản trị viên. |

Một chênh lệch trùng giá trị của một dòng chỉ là đầu mối. Ví dụ T06 bằng 430 chứ không phải 370 vì vừa loại R02 vừa thêm R09. Phải so tập dòng hai phía, không chỉ tìm một khoản bằng chênh lệch ròng.

## Bài thực hành

Các bài độc lập, không mang thay đổi của bài trước sang bài sau. Bài 1–3 dùng bảng R01–R11 mục 7.1; nếu không nói khác, giữ PostingDate, công ty 1000, POSTED, EUR, quyền đủ cho công ty 1000 và snapshot 08:30 ngày 17/12/2026. Bài 4–5 có đầu vào riêng; mọi đầu ra là thiết kế/tính toán học tập, chưa phải bằng chứng chạy SAP.

### Bài 1: Lập hợp đồng và tính giá trị

Dùng bảng R01–R11, snapshot 08:30. Định nghĩa KPI là giá trị POSTED công ty 1000 trong **các ngày đã hoàn tất của tháng hiện tại**, với ngày tham chiếu 17/12/2026.

1. Chọn trục ngày, biên đầu và biên cuối.
2. Liệt kê dòng được chọn và tổng.
3. Viết nhãn phụ để người xem không nhầm với số liệu gồm cả ngày 17/12.

### Bài 2: Kiểm tra điều hướng

Tile đang theo PostingDate 01–17/12 và hiển thị 470. Báo cáo đích cũng hiển thị tháng 12 nhưng tổng là 430. Cả hai dùng cùng snapshot và quyền; báo cáo đích dùng DocumentDate.

1. Nêu hai dòng gây khác biệt.
2. Tính chênh lệch và giải thích vì sao chỉ nhìn nhãn “tháng 12” là chưa đủ.
3. Đề xuất bằng chứng phải lưu để nghiệm thu việc sửa.

### Bài 3: Phân biệt đổi ngày và đổi dữ liệu

Từ cấu hình chuẩn, thực hiện độc lập:

- A: giữ ngày tham chiếu 17/12, đổi sang snapshot có R10.
- B: đổi ngày tham chiếu thành 18/12, giữ snapshot 08:30 ngày 17/12.
- C: thực hiện cả hai thay đổi.

Tính ba giá trị, giải thích nguồn gốc tăng và chọn ca cần chạy trước nếu muốn kiểm tra riêng logic ngày tương đối.

### Bài 4: Thiết kế kiểm thử biên

Một KPI theo timestamp nghiệp vụ chọn ngày 17/12/2026 tại UTC+07:00. Hãy:

1. Viết hai biên UTC dạng khoảng nửa mở.
2. Tạo ba timestamp để kiểm thử: đúng biên đầu, ngay trước biên cuối và đúng biên cuối.
3. Nêu kỳ vọng bao gồm/loại trừ từng bản ghi.
4. Giải thích vì sao không tự áp dụng chuyển đổi này cho trường PostingDate chỉ mang ngày.

### Bài 5: Thiết kế cấu hình và nghiệm thu theo quyền

Một nguồn giả lập độc lập, không liên quan R01–R11, có 4 dòng duy nhất, cùng tiền tệ EUR và đều đã có trong snapshot 09:00 UTC+07:00 ngày 02/01/2027:

| ID | CompanyCode | PostingDate | Status | SignedNetAmount |
|---|---|---|---|---:|
| S1 | 1000 | 2026-12-31 | POSTED | 90 |
| S2 | 1000 | 2027-01-01 | POSTED | 40 |
| S3 | 1000 | 2027-01-02 | POSTED | -10 |
| S4 | 2000 | 2027-01-01 | POSTED | 70 |

Mỗi ID là một dòng chứng từ, không có join. Tester_A chỉ được đọc công ty 1000; Tester_B được đọc cả 1000 và 2000. Yêu cầu KPI cộng giá trị POSTED từ đầu tháng lịch đến hết ngày tham chiếu 02/01/2027, mặc định công ty 1000 nhưng người dùng có thể bỏ lọc công ty. Báo cáo đích phải giữ cùng ngữ cảnh và không vượt quyền.

Đầu ra cần có: (1) phiếu cấu hình ngắn nêu measure/tổng hợp, biên ngày, quyền và snapshot; (2) ba kết quả kèm tập ID cho mặc định công ty 1000, A bỏ lọc, B bỏ lọc; (3) ba tiêu chí Given–When–Then kiểm tra điều hướng, bỏ lọc theo quyền và đổi ngày tham chiếu sang 01/02/2027 trong khi cố ý giữ snapshot cũ. Với ca cuối, thiết kế phải phân biệt tập rỗng với lỗi nguồn; không tự bổ sung dữ liệu ngoài bảng.

## Câu hỏi tự kiểm tra

1. Vì sao đổi từ `0,47k EUR` sang `470 EUR` không chứng minh phép tính KPI đã thay đổi?
2. Một bộ lọc công ty bị ẩn có thể thay thế kiểm soát quyền dữ liệu không?
3. Vì sao chọn cùng tháng 12 chưa đủ để tile và báo cáo chi tiết phải bằng nhau?
4. Có thể dùng tổng giá trị tồn kho cuối mỗi ngày làm tồn kho cuối tháng không?
5. KPI hôm nay tăng 40 trong khi ngày ghi sổ và bộ lọc không đổi. Cần kiểm tra gì trước khi kết luận lỗi?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

**Bài 1:** Chọn PostingDate từ 01/12 đến hết 16/12, hoặc viết `>= 2026-12-01 AND < 2026-12-17`. Chọn R02, R03, R04, R05; tổng `100 + 200 - 30 + 150 = 420 EUR`. Nhãn gợi ý: “Công ty 1000 · ghi sổ 01–16/12/2026 · các ngày đã hoàn tất · dữ liệu 08:30 ngày 17/12”. Không lấy R10 vì snapshot chưa có dòng đó.

**Bài 2:** Báo cáo theo DocumentDate loại R02, vì ngày chứng từ 30/11, và thêm R09, vì ngày chứng từ 16/12. Tổng `470 - 100 + 60 = 430`; chênh lệch báo cáo trừ tile là `-40 EUR`. Phải lưu trường ngày, biên đã phân giải, tham số/bộ lọc hiệu lực, nguồn, quyền thử nghiệm, snapshot và danh sách khóa dòng. Sau sửa về cùng trục ngày, tập dòng và tổng phải khớp; không chỉ sửa nhãn.

**Bài 3:** A bằng `510 EUR`, tăng 40 do R10 đến nguồn; B bằng `530 EUR`, tăng 60 do khoảng ngày mở rộng tới R09; C bằng `570 EUR`, tăng tổng cộng 100. Chạy B để cô lập logic đổi ngày, đồng thời lưu rõ việc cố ý dùng snapshot cũ. Chạy A để cô lập độ mới dữ liệu. Không gọi C là bằng chứng riêng cho một trong hai cơ chế.

**Bài 4:** Khoảng UTC là `[2026-12-16T17:00:00Z, 2026-12-17T17:00:00Z)`. Bản ghi đúng `2026-12-16T17:00:00Z` được lấy; bản ghi `2026-12-17T16:59:59.999Z` được lấy nếu nguồn hỗ trợ độ chính xác đó; bản ghi đúng `2026-12-17T17:00:00Z` bị loại. Với PostingDate chỉ có ngày, cần so ngày theo ngữ nghĩa trường; không coi nó là một timestamp lúc 00:00 rồi tự dịch ngày.

**Bài 5:** Phiếu dùng `SUM(SignedNetAmount)`, mỗi ID một dòng, `Status=POSTED`, mặc định `CompanyCode=1000`, PostingDate trong `[2027-01-01, 2027-01-03)`, tháng lịch Gregory, ngày tham chiếu 02/01/2027, EUR và snapshot 09:00 cùng ngày. Quyền backend không thay đổi khi bỏ bộ lọc. Mặc định được S2 và S3, tổng `40 - 10 = 30 EUR` cho cả A và B; A bỏ lọc vẫn chỉ S2/S3 và 30 EUR; B bỏ lọc được S2/S3/S4, tổng `100 EUR`. S1 ngoài tháng 1 nên bị loại dù đã có trong snapshot.

Ba tiêu chí nghiệm thu mẫu:

- **Given** Tester_A, mặc định công ty 1000 và ngữ cảnh trên, **When** mở đích từ tile, **Then** đích có đúng S2/S3, tổng gốc 30 EUR, cùng PostingDate, biên ngày và snapshot; chỉ cùng nhãn MTD chưa đạt.
- **Given** cùng snapshot và biên ngày, **When** lần lượt A/B bỏ lọc công ty, **Then** A vẫn 30 EUR không có S4, B là 100 EUR có S4. Khác tổng là đúng vì khác quyền, không phải lý do nới quyền A.
- **Given** snapshot cũ chỉ có S1–S4 và truy vấn thành công, **When** ngày tham chiếu chuyển sang 01/02/2027, **Then** MTD phân giải `[2027-02-01, 2027-02-02)` và tập dòng rỗng cho cả A/B; hiển thị trạng thái không có dữ liệu theo hợp đồng. Nếu ứng dụng quy ước tổng tập rỗng là 0, vẫn phải giữ bằng chứng tập rỗng và mốc dữ liệu cũ; lỗi dịch vụ không được báo như phép tính thành công bằng 0.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–5</summary>

1. Đây có thể chỉ là thay đổi định dạng rút gọn; kiểm tra giá trị gốc và đơn vị trước.
2. Không. Ẩn giao diện không bảo vệ dữ liệu; quyền cần được thực thi tại lớp dữ liệu/dịch vụ phù hợp.
3. Có thể khác trục ngày, ngày tham chiếu, trạng thái, công ty, nguồn, quyền, measure, tham số hoặc mốc dữ liệu. Phải đối chiếu ngữ cảnh hiệu lực.
4. Không. Tồn kho là số dư tại thời điểm; phải xác định quy tắc lấy giá trị cuối kỳ hoặc tái dựng số dư đúng mô hình, không cộng các snapshot ngày.
5. Kiểm tra mốc cập nhật và tập dòng mới/điều chỉnh; R10 minh họa một dòng đến muộn mang ngày ghi sổ cũ. Đồng thời xác nhận biên ngày tương đối chưa đổi và không có khác biệt nguồn/quyền.

</details>

## Checklist nghiệm thu cấu hình

- [ ] Câu hỏi nghiệp vụ và ý nghĩa measure được viết rõ.
- [ ] Mức hạt, khóa dòng và phép tổng hợp đã kiểm tra bằng chứng từ mẫu.
- [ ] Dòng giảm, đảo hoặc điều chỉnh được xử lý đúng quy tắc dấu của nguồn.
- [ ] Tiền tệ/đơn vị và quy tắc chuyển đổi không chỉ là nhãn hiển thị.
- [ ] Tham số được phân biệt với bộ lọc; đầu vào bắt buộc không bị bỏ qua.
- [ ] Biểu thức nhiều giá trị và loại trừ được mô tả rõ quan hệ logic.
- [ ] Trục ngày, lịch và ngày tham chiếu đã chốt.
- [ ] Cả biểu thức tương đối và biên ngày cụ thể đã được ghi bằng chứng.
- [ ] Múi giờ chỉ được áp dụng phù hợp kiểu dữ liệu; ca biên đã chạy.
- [ ] Phạm vi quyền thử nghiệm được biết và không dùng bộ lọc ẩn thay bảo mật.
- [ ] Tile, báo cáo đích và nguồn đối soát có ngữ cảnh tương thích đã xác nhận.
- [ ] Mốc cập nhật dữ liệu được lưu; dữ liệu đến muộn có ca kiểm thử riêng.
- [ ] Giá trị gốc, biểu diễn rút gọn và trạng thái không có dữ liệu/lỗi không bị đánh đồng.
- [ ] Xu hướng so sánh có cùng cơ sở hoặc nhãn nêu rõ khác biệt.

**Kết luận:** cấu hình KPI không dừng ở chọn một measure rồi lưu bộ lọc. Một cấu hình tốt phải cho phép người khác lấy đúng nguồn, đúng phạm vi, đúng thời gian và tái hiện được cả con số lẫn tập chứng từ tạo ra nó.

## Tài liệu tham khảo

Các liên kết dưới đây dùng để xác minh khả năng sản phẩm; chọn đúng edition, release và SAPUI5 version tương ứng hệ thống thực hành. Số liệu và hồ sơ R01–R11 trong bài là thiết kế học tập độc lập, không sao chép dữ liệu SAP.

1. [Creating a KPI, Manage KPIs and Reports, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?version=2608.500): các thành phần cấu hình và biểu diễn KPI.
2. [Create Evaluation, SAP Smart Business Service](https://help.sap.com/docs/smart-business-service/smart-business-service-modeler-apps/create-evaluation): ý nghĩa evaluation trong phạm vi sản phẩm này.
3. [Aggregation Annotations, ABAP Programming Model for SAP Fiori](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/5e5d319bd1a74552b99a36dfc739f74d.html?version=202110.002): ngữ nghĩa tổng hợp; đối chiếu hỗ trợ theo analytical engine và release.
4. [CDS View Entity, Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions): đầu vào và hành vi chuyển đổi đơn vị/tiền tệ.
5. [Enabling Semantic Operators in the Filter Bar, SAPUI5 1.108](https://help.sap.com/docs/SAPUI5/538009aec85e4e99b31f4d2de2443abe/fef65d03d01a4b2baca28983a5449cf7.html?version=1.108): ngày ngữ nghĩa, khác biệt V2/V4 và lưu ý điều hướng; cần đối chiếu phiên bản đang dùng.
6. [Access Control, ABAP Data Models](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): phạm vi dữ liệu được phép đọc và giới hạn suy luận về bảo vệ view bọc.
7. [Configuration Settings, Aging Analysis, SAP Smart Business](https://help.sap.com/saphelp_ssb/helpdata/en/ce/eca85349552009e10000000a441470/content.htm?no_cache=true): ví dụ tham số ngày chốt và tiền tệ của một nội dung nghiệp vụ cụ thể.
