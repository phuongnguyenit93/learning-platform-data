# Kiểm chứng dự báo, điều chỉnh theo sự kiện và nhu cầu đồng thuận từ dữ liệu sản phẩm, địa điểm và khách hàng

## 1. Mục tiêu và vị trí trong quy trình SAP IBP

Trong **SAP Integrated Business Planning (SAP IBP)**, dự báo thống kê chỉ là điểm xuất phát để lập kế hoạch nhu cầu. Doanh nghiệp còn phải kiểm tra chất lượng dữ liệu và sai số dự báo, ghi nhận các sự kiện có khả năng làm thay đổi nhu cầu, sau đó thống nhất một con số giữa Kinh doanh, Marketing, Tài chính và nhóm Lập kế hoạch. Kết quả của bước *demand review* thường được gọi là **nhu cầu đồng thuận** (*consensus demand*).

Bài học thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để phát hiện sai lệch. Trọng tâm ở đây là **kiểm chứng nghiệp vụ và truy vết dữ liệu** khi xây dựng nhu cầu, không phải lựa chọn một thuật toán dự báo cụ thể.

Sau bài này, người học có thể:

1. Xác định dữ liệu và cấp hoạch định (*planning level*) phù hợp với **sản phẩm – địa điểm – khách hàng – kỳ thời gian**.
2. Kiểm tra lịch sử nhu cầu, dự báo thống kê và sai số mà không dùng dữ liệu tương lai hoặc dữ liệu bị thiếu để tạo kết quả sai lệch.
3. Tính riêng tác động ròng của khuyến mãi, mở bán, thay đổi giá hoặc sự kiện khác; kiểm soát tình trạng cộng trùng.
4. Đối chiếu đề xuất của các phòng ban để chốt nhu cầu đồng thuận, lưu dấu vết phiên bản và chuyển sang rà soát khả năng cung ứng.
5. Phân biệt **nhu cầu thị trường** với **khối lượng đáp ứng được** và giải thích chênh lệch cho Sales, Supply Planning và Finance.

Luồng nghiệp vụ tham khảo:

```mermaid
flowchart LR
    A[Đối chiếu dữ liệu chủ và lịch sử] --> B[Dự báo nền]
    B --> C[Kiểm chứng sai số và ngoại lệ]
    C --> D[Điều chỉnh theo sự kiện]
    D --> E[Demand review và chốt đồng thuận]
    E --> F[Supply review và đối soát tài chính]
    F --> G[Theo dõi thực tế và giá trị điều chỉnh]
    G --> A
```

> **Phân biệt cần nhớ:** *Statistical forecast* là dự báo tạo từ dữ liệu và mô hình; *baseline forecast* là dự báo nền đã chọn để đánh giá và điều chỉnh; *consensus demand* là nhu cầu được các bên thống nhất theo quy trình; *constrained demand* là phần nhu cầu có thể đáp ứng theo các ràng buộc cung ứng đã mô hình hóa. Tên key figure, luồng sao chép dữ liệu và cách phê duyệt cụ thể phụ thuộc **planning area** của từng doanh nghiệp.

## 2. Chuẩn hóa dữ liệu sản phẩm, địa điểm và khách hàng

### 2.1. Chọn đúng hạt dữ liệu

Một hạt dữ liệu tham chiếu cho ví dụ trong bài là:

`(Product ID, Location ID, Customer ID, Week, Version) → Quantity (thùng)`

Trong SAP IBP, **planning level** quyết định các chiều dùng để lưu và tính key figure, còn **time profile** xác định cấp thời gian như ngày, tuần, tháng. Không phải mọi dự án đều lập kế hoạch ở cấp khách hàng; có nơi lập kế hoạch theo **nhóm khách hàng** hoặc chỉ theo **sản phẩm – địa điểm**. Nếu phải phân rã từ cấp tổng xuống cấp chi tiết, cần có quy tắc phân bổ và kiểm chứng tổng trước/sau phân bổ.

| Thành phần | Dữ liệu nghiệp vụ cần nhận diện | Kiểm tra chức năng |
|---|---|---|
| **Sản phẩm (Product)** | Mã vật tư/SKU, họ sản phẩm, trạng thái bán, đơn vị đo cơ sở, hệ số đổi đơn vị | Không trộn mã cũ/mới; xác nhận SKU đang hiệu lực, các gói đóng khác nhau và đơn vị dự báo. |
| **Địa điểm (Location)** | Nhà máy, trung tâm phân phối, điểm giao hàng hoặc vùng lập kế hoạch | Làm rõ địa điểm thể hiện nguồn xuất hàng hay địa chỉ nhận hàng; đối chiếu mapping với plant/DC trong ERP. |
| **Khách hàng (Customer)** | Khách hàng bán cho (*sold-to*), nhận hàng (*ship-to*), kênh/nhóm khách hàng | Chọn đúng cấp khách hàng theo mô hình; tránh cộng hai lần khi một khách hàng xuất hiện dưới nhiều kênh hoặc cấp phân cấp. |
| **Thời gian (Time)** | Ngày chứng từ, ngày giao/ghi nhận, tuần/tháng kế hoạch, lịch tài chính | Quy đổi về cùng múi giờ, lịch tuần và kỳ; tránh chuyển sai tuần tại ranh giới tháng/năm. |
| **Thực tế (Actuals)** | Lượng giao hàng, xuất hóa đơn, đơn bán, POS, trả hàng, hàng bị hủy | Quy định chính xác *actual* dùng để đo dự báo; loại giao dịch trùng và kiểm tra trả hàng/đơn hủy. |
| **Tín hiệu tương lai** | Đơn đặt hàng, cơ hội bán, lịch khuyến mãi, giá dự kiến, sự kiện khách hàng | Phân biệt dữ liệu đã được phản ánh trong dự báo với tác động mới cần điều chỉnh. |

Ví dụ: một đơn bán ghi **120 chai**, trong khi hệ thống hoạch định dùng **thùng** và dữ liệu chủ quy định **1 thùng = 12 chai**. Lượng đưa vào chuỗi thời gian phải là **10 thùng**, không được nhập `120` rồi cộng trực tiếp vào dự báo `10 thùng`. Hệ số quy đổi cần gắn với SKU và thời hạn hiệu lực thích hợp.

### 2.2. Kiểm tra chất lượng trước khi đánh giá dự báo

Thực hiện tối thiểu các đối soát sau:

1. **Khóa và liên kết:** mọi bản ghi phải tham chiếu được đến sản phẩm, địa điểm, khách hàng và thời kỳ hợp lệ. Tìm bản ghi chưa mapping, mapping nhiều-đến-nhiều ngoài ý muốn và chiều dữ liệu bị bỏ trống.
2. **Tính duy nhất:** ở cùng hạt dữ liệu, nguồn, phiên bản và chỉ tiêu, không có bản ghi lặp khiến lượng được cộng hai lần. Khi đối chiếu giữa cấp SKU và cấp nhóm, không cộng cả tổng cha lẫn các dòng con.
3. **Đơn vị và dấu:** lượng phải có cùng đơn vị; lượng trả hàng, hủy đơn, điều chỉnh giảm phải có quy tắc dấu rõ ràng.
4. **Lịch sử có ý nghĩa:** phân biệt `0` thực sự không có nhu cầu với **không có dữ liệu**. Nếu thiếu hàng khiến lượng giao giảm, doanh số giao hàng chỉ phản ánh **nhu cầu đã được phục vụ**, có thể thấp hơn nhu cầu thị trường.
5. **Tính đối chiếu:** tổng Actuals của kỳ theo nguồn nghiệp vụ phải khớp tổng đã chuyển sang SAP IBP sau các quy tắc lọc, đổi đơn vị và thời gian; mọi sai lệch cần có danh sách chứng từ giải thích.
6. **Ngày hiệu lực:** sản phẩm ngừng bán, khách hàng chuyển vùng, địa điểm thay thế hoặc đổi kênh phải được xử lý phù hợp; tránh dùng cấu trúc tổ chức hiện tại để giải thích sai lịch sử.

**Ví dụ đối chiếu:** SAP S/4HANA có 1.200 chai được ghi nhận giao trong một tuần; quy đổi thành 100 thùng. Nếu SAP IBP hiện 110 thùng, cần kiểm tra các dòng giao trùng, chứng từ trả hàng, logic xác định tuần, mã khách hàng và quy tắc đổi đơn vị trước khi nhận định dự báo sai.

## 3. Kiểm chứng dự báo: so đúng hạt, đúng thời điểm, đúng công thức

### 3.1. Chuẩn bị đường cơ sở

Quy trình thực hành:

1. Chốt **phạm vi và chân trời dự báo**: SKU nào, địa điểm nào, nhóm khách hàng nào, bao nhiêu tuần/tháng, dùng đơn vị gì.
2. Chốt nguồn *actuals* và xử lý dữ liệu bất thường: thiếu hàng, hàng trả, khuyến mãi đã xảy ra, đơn hàng dự án một lần, ra mắt/ngừng bán. Gắn cờ ngoại lệ thay vì tùy tiện xóa các kỳ không thuận lợi.
3. Chạy hoặc nhận dự báo thống kê; lưu **baseline** và **snapshot theo thời điểm lập dự báo** để so sánh về sau. Ví dụ, dự báo cho tháng 7 được chốt từ cuối tháng 6 thì khi đo chất lượng phải dùng đúng snapshot đó.
4. Đo sai số tại cấp chi tiết và cấp tổng. Ưu tiên những chuỗi đóng góp lớn vào lượng bán hoặc có biến động lớn, đồng thời kiểm tra chuỗi mới, gián đoạn và chuỗi có nhiều kỳ bằng 0.
5. Ghi nhận lý do cho các chuỗi cần điều chỉnh thủ công; không điều chỉnh hàng loạt chỉ vì sai số của một kỳ riêng lẻ.

### 3.2. Các thước đo cơ bản

Với `F_t` là lượng dự báo **đã chốt tại mốc đánh giá** cho kỳ `t`, `A_t` là lượng thực tế cùng định nghĩa và đơn vị:

\[
\mathrm{WAPE}=\frac{\sum_t\left|F_t-A_t\right|}{\sum_t A_t}\times100\%
\]

\[
\mathrm{Bias}=\frac{\sum_t(F_t-A_t)}{\sum_t A_t}\times100\%
\]

Theo **quy ước dấu của bài này**, Bias dương là dự báo cao hơn thực tế và Bias âm là dự báo thấp hơn thực tế. Một hệ thống hoặc báo cáo khác có thể quy ước dấu ngược lại; luôn kiểm tra công thức đã cấu hình. WAPE không xác định khi tổng actual của tập đo bằng 0; không tự gán kết quả là 0% hay 100%. Với chuỗi nhu cầu gián đoạn, cân nhắc thêm các thước đo phù hợp như MASE và so sánh theo nhóm sản phẩm.

Ví dụ kiểm tra cùng một nhóm sản phẩm–địa điểm–khách hàng, đơn vị **thùng**:

| Tuần đã hoàn thành | Baseline `F` | Actual `A` | `F - A` | `|F - A|` |
|---|---:|---:|---:|---:|
| W1 | 1.000 | 980 | +20 | 20 |
| W2 | 1.050 | 1.100 | -50 | 50 |
| W3 | 900 | 1.000 | -100 | 100 |
| W4 | 1.150 | 1.200 | -50 | 50 |
| **Tổng** | **4.100** | **4.280** | **-180** | **220** |

- `WAPE = 220 / 4.280 × 100% ≈ 5,14%`.
- `Bias = -180 / 4.280 × 100% ≈ -4,21%`: dự báo có xu hướng **thiếu** nhu cầu ở giai đoạn được đo.

Con số tổng hợp che giấu sai lệch theo khách hàng hoặc vùng; cần mở rộng phân tích từ cấp tổng xuống từng nhóm đóng góp. Không lấy dự báo đã được sửa **sau khi biết actual** để đánh giá chất lượng của kỳ đã qua, vì tạo sai số thấp giả tạo.

### 3.3. Đánh giá giá trị của bước điều chỉnh

**Forecast Value Add (FVA)** đo việc một bước xử lý có giúp cải thiện dự báo hay không. Cách tính minh họa khi lấy WAPE làm thước đo:

`FVA (điểm phần trăm) = WAPE trước điều chỉnh − WAPE sau điều chỉnh`.

Chẳng hạn, WAPE baseline là `12%`, sau điều chỉnh của Sales là `10%` trên **cùng kỳ, cùng tập sản phẩm–địa điểm–khách hàng và cùng snapshot đánh giá**, thì FVA là `+2 điểm phần trăm`. Nếu WAPE sau điều chỉnh là `14%`, FVA bằng `-2 điểm phần trăm`: điều chỉnh đã làm kết quả xấu đi. FVA nên được đánh giá qua nhiều chu kỳ, không kết luận từ một sự kiện riêng lẻ.

## 4. Điều chỉnh theo sự kiện mà không cộng trùng nhu cầu

Sự kiện có thể làm tăng hoặc giảm nhu cầu: khuyến mãi, khai trương cửa hàng, thay đổi bảng giá, ngừng bán, ra mắt SKU, thời tiết đặc biệt, thay đổi hợp đồng hoặc mất một khách hàng lớn. Các hoạt động đã nằm trong lịch sử hoặc đã được mô hình dự báo sử dụng làm biến đầu vào **không tự động trở thành khoản cộng thêm**.

Mỗi đề xuất điều chỉnh nên có hồ sơ kiểm toán tối thiểu:

| Trường cần lưu | Ví dụ / mục đích |
|---|---|
| `Event ID`, loại, trạng thái | `EV-PROMO-01`, khuyến mãi, đã xác nhận; giúp tránh nhập trùng. |
| Thời gian tác động | Tuần T; ngày bắt đầu/kết thúc và khoảng chuyển nhu cầu giữa các tuần nếu có. |
| Phạm vi | SKU, địa điểm, khách hàng hoặc nhóm khách hàng chịu tác động. |
| Baseline đã dùng | 800 thùng ở phân đoạn được điều chỉnh, phiên bản và thời điểm khóa. |
| Cách ước tính tác động | Uplift 20% từ sự kiện tương tự hoặc thỏa thuận có bằng chứng. |
| Tác động âm liên quan | Giảm 40 thùng ở kênh khác vì khách chuyển nơi mua (*cannibalization*). |
| Chủ sở hữu và bằng chứng | Marketing/Sales, mã chiến dịch, thông báo khách hàng, kỳ xác nhận. |
| Người duyệt và lý do sửa | Ai chấp thuận, thời điểm sửa, giá trị cũ/mới; phục vụ truy vết. |

Công thức nghiệp vụ đơn giản ở cùng một hạt dữ liệu là:

`Nhu cầu đề xuất = Baseline + Tác động tăng được duyệt − Tác động giảm được duyệt`.

Quy trình kiểm chứng sự kiện:

1. **Kiểm tra điểm xuất phát:** dự báo nền đã bao gồm hiệu ứng khuyến mãi/giá/mùa vụ chưa? Nếu đã có, chỉ đưa vào **phần thay đổi ròng chưa được tính**, hoặc tái tính baseline không chứa sự kiện để so sánh công bằng.
2. **Kiểm tra bằng chứng:** ưu tiên lịch chương trình được duyệt, số lượng đặt trước, số bán tại điểm bán của sự kiện tương tự; ghi rõ độ tin cậy và giả định. Một cơ hội chưa xác nhận không tương đương đơn hàng chắc chắn.
3. **Kiểm tra phạm vi:** tác động chỉ áp cho SKU, địa điểm, khách hàng, kỳ có hiệu lực; không nhân cùng uplift ở cả cấp tổng và cấp chi tiết.
4. **Tính tác động ròng:** xem xét dịch chuyển đơn hàng giữa tuần, chuyển kênh, thay thế SKU, hiệu ứng *mua trước* và *giảm mua sau*. Tổng tác động toàn doanh nghiệp có thể nhỏ hơn mức tăng tại một kênh.
5. **Kiểm tra đơn hàng tương lai:** nếu lượng đơn đã được dùng để xây dựng consensus hoặc để *forecast consumption*, không cộng thêm nguyên lượng đơn một lần nữa. Cơ chế tiêu thụ dự báo bằng đơn bán phụ thuộc cấu hình quy trình SAP IBP.
6. **Gắn thời hạn:** sự kiện chỉ ảnh hưởng trong thời gian được duyệt; hết kỳ phải tự hết hiệu lực theo quy trình, không để một khoản điều chỉnh một lần kéo dài vô thời hạn.

## 5. Ví dụ xuyên suốt: từ baseline đến consensus demand

### 5.1. Bộ dữ liệu giả định

Doanh nghiệp phân phối sản phẩm `SP-IBP01`. Kỳ kế hoạch là **tuần T**, đơn vị thống nhất **thùng**, tại hai địa điểm `HCM` và `HN`, cho hai khách hàng `KH01` (chuỗi siêu thị) và `KH02` (kênh trực tuyến). Mọi con số dưới đây đều là dữ liệu minh họa, không phải dữ liệu SAP thực tế.

Sales và Marketing đưa ra hai sự kiện đã được xác minh:

- `EV-PROMO-01`: khuyến mãi `SP-IBP01` cho `KH01` tại `HCM`, dự kiến tăng **20% trên baseline 800 thùng**, tức **+160 thùng**. Sự kiện đồng thời chuyển một phần khách từ `KH02` tại `HCM`, dự kiến **−40 thùng** ở phân đoạn đó.
- `EV-OPEN-02`: mở điểm bán của `KH01` tại `HN`, dự kiến **+120 thùng** so với baseline tại phân đoạn tương ứng. Sales đã kiểm tra phần tăng này chưa nằm trong dự báo và chưa được cộng từ đơn hàng riêng.

### 5.2. Bảng điều chỉnh có thể kiểm toán

| Sản phẩm | Địa điểm | Khách hàng | Baseline | `EV-PROMO-01` | `EV-OPEN-02` | Consensus đề xuất |
|---|---|---|---:|---:|---:|---:|
| SP-IBP01 | HCM | KH01 | 800 | +160 | 0 | **960** |
| SP-IBP01 | HCM | KH02 | 400 | −40 | 0 | **360** |
| SP-IBP01 | HN | KH01 | 600 | 0 | +120 | **720** |
| SP-IBP01 | HN | KH02 | 200 | 0 | 0 | **200** |
| **Tổng** | | | **2.000** | **+120** | **+120** | **2.240** |

Đối soát tổng: `2.000 + 160 − 40 + 120 = 2.240 thùng`. Trong cột `EV-PROMO-01`, tác động ròng là `+120`, vì đã trừ lượng dịch chuyển kênh; cột `EV-OPEN-02` là `+120`. Nếu chỉ cộng +160 và +120 mà bỏ −40, tổng sẽ bị nâng sai lên 2.280 thùng.

Kiểm tra theo địa điểm:

| Địa điểm | Baseline | Consensus | Chênh lệch nhu cầu |
|---|---:|---:|---:|
| HCM | 1.200 | **1.320** | +120 |
| HN | 800 | **920** | +120 |
| **Toàn hệ thống** | **2.000** | **2.240** | **+240** |

Kiểm tra theo khách hàng: `KH01 = 960 + 720 = 1.680 thùng`, `KH02 = 360 + 200 = 560 thùng`; tổng `1.680 + 560 = 2.240 thùng`. Hai chiều địa điểm và khách hàng phải cùng cho một tổng khi lọc **đúng tập bản ghi và cùng một phiên bản**.

### 5.3. Supply review và ảnh hưởng tài chính

Giả sử năng lực đáp ứng trong tuần T (sau khi xét các ràng buộc đang có) là tối đa **1.250 thùng tại HCM** và **900 thùng tại HN**, đồng thời giả sử không có khả năng chuyển hàng giữa hai địa điểm trong tuần:

| Địa điểm | Consensus demand | Năng lực đáp ứng tối đa | Lượng đáp ứng được trong ví dụ | Thiếu hụt |
|---|---:|---:|---:|---:|
| HCM | 1.320 | 1.250 | 1.250 | **70** |
| HN | 920 | 900 | 900 | **20** |
| **Tổng** | **2.240** | **2.150** | **2.150** | **90** |

Đây chỉ là phép kiểm tra năng lực đơn giản; thuật toán supply planning thực tế còn xét tồn kho đầu kỳ, nguồn tiếp tế, lead time, khả năng vận chuyển, ưu tiên khách hàng và nhiều ràng buộc khác. **Nhu cầu đồng thuận tại demand review vẫn là 2.240 thùng; 2.150 thùng là lượng đáp ứng được theo giả định cung ứng**. Nếu cuộc họp điều hành quyết định tái phân bổ hoặc sửa kế hoạch chốt cuối, phải lưu thành quyết định/phiên bản riêng.

Giả sử **giá kế hoạch đồng nhất 300.000 VND/thùng**, chưa xét thuế và chiết khấu:

- Doanh thu kế hoạch theo consensus: `2.240 × 300.000 = 672.000.000 VND`.
- Doanh thu tương ứng lượng đáp ứng được: `2.150 × 300.000 = 645.000.000 VND`.
- Doanh thu có nguy cơ chưa thực hiện do thiếu đáp ứng: `90 × 300.000 = 27.000.000 VND`.

Finance cần đối chiếu giá kế hoạch, chính sách chiết khấu và ngân sách trước khi dùng kết quả để ra quyết định. Không đồng nhất **doanh thu kế hoạch** với **doanh thu đã ghi nhận trên chứng từ FI**.

## 6. Chuyển quy trình nghiệp vụ thành thao tác kiểm chứng trong SAP IBP

SAP IBP cung cấp *planning area*, *master data*, *planning levels*, *key figures*, *versions*, *planning views*, ứng dụng theo dõi và các cơ chế chạy tác vụ. Có thể sử dụng **SAP IBP, add-in cho Microsoft Excel** hoặc **Planner Workspaces** tùy quyền và cấu hình hệ thống. Với vùng kế hoạch mẫu **SAPIBP1**, tài liệu SAP mô tả các chỉ tiêu tham khảo như `ACTUALSQTY`, `SOPDEMANDPLANNINGQTY`, `CONSENSUSDEMANDQTY` và `CONSTRAINEDDEMAND`. **Không mặc định hệ thống triển khai có đúng những tên này, hay công thức và quyền ghi giống mẫu**; cần kiểm tra planning area đang kích hoạt.

| Bước | Vai trò chính | Hành động và kết quả cần kiểm chứng |
|---|---|---|
| 1. Khóa đầu vào | Demand Planner, quản trị dữ liệu | Xác nhận kỳ, phiên bản, tập Product/Location/Customer; đối soát actuals từ ERP và số lượng thiếu mapping. |
| 2. Tạo baseline | Demand Planner | Chạy/nhận dự báo; lưu snapshot theo thời điểm; kiểm tra logic dự báo, tồn tại của các chuỗi và phạm vi thực hiện. |
| 3. Đánh giá ngoại lệ | Demand Planner | Kiểm tra WAPE/Bias theo phân đoạn, outlier, SKU mới và chuỗi có thiếu hàng; lập danh sách cần xem xét. |
| 4. Ghi nhận sự kiện | Sales, Marketing | Cung cấp Event ID, uplift hoặc lượng giảm, phạm vi, ngày hiệu lực, bằng chứng; so với baseline để tránh cộng trùng. |
| 5. Hòa giải | Demand Planner, Sales, Marketing, Finance | So sánh đề xuất từ các bên, khả năng bán, giá/chiết khấu, ngân sách; thống nhất lượng và ghi lại lý do chấp thuận/bác bỏ. |
| 6. Chốt demand review | Người có thẩm quyền phê duyệt | Chốt key figure/phiên bản consensus theo quy trình nội bộ; bảo toàn snapshot và lịch sử thay đổi. |
| 7. Rà soát cung ứng | Supply Planner, Logistics, Procurement/Production | So sánh consensus với tồn kho, năng lực, nguồn cung, lead time và lượng đáp ứng được; nêu thiếu hụt và kịch bản xử lý. |
| 8. Đối soát tài chính | Finance/Controlling | Kiểm tra lượng × giá kế hoạch, doanh thu, chi phí, tác động biên lợi nhuận; giải thích chênh lệch với AOP và dữ liệu FI khi đủ điều kiện. |
| 9. Theo dõi sau kỳ | Demand Planner, bộ phận chủ sự kiện | So actual đã được đối soát với snapshot đã chốt, đo WAPE/Bias/FVA và cập nhật giả định cho kỳ sau. |

Trong bước 5, một *consensus meeting* hiệu quả phải trả lời được: **Ai đề xuất thay đổi? Thay đổi áp dụng cho những khóa dữ liệu nào? Tác động ròng bao nhiêu? Có chứng cứ gì? Ai duyệt? Tổng của các cấp có khớp không?** Việc “đồng thuận” không có nghĩa lấy trung bình máy móc ý kiến các phòng ban.

### Phân biệt forecast với đơn bán khi chuyển sang supply planning

Trong một số cấu hình, **forecast consumption** giảm phần dự báo chưa được phục vụ bằng lượng đơn bán thực tế phù hợp, để tránh đưa cùng một nhu cầu vào thuật toán cung ứng hai lần. Ví dụ, consensus là 500 thùng cho một nhóm sản phẩm–khách hàng, có 180 thùng đơn đã xác nhận thuộc đúng phạm vi/kỳ và đáp ứng điều kiện tiêu thụ dự báo: hệ thống có thể cần xem **forecast còn mở 320 thùng** và **đơn 180 thùng**, thay vì cộng 500 + 180 = 680. Đây là ví dụ khái niệm; kết quả thực tế phụ thuộc quy tắc *forecast consumption*, kỳ tiêu thụ, phân đoạn, đơn đã giao và cách lập kế hoạch được sử dụng.

Đối với SAP S/4HANA, kiểm tra quan hệ giữa dữ liệu chủ vật tư, business partner/khách hàng, plant/DC, chứng từ SD (sales order, delivery, billing), hàng tồn MM và khả năng sản xuất/mua hàng PP/MM. Dữ liệu FI/CO phản ánh giá trị thực tế theo quy tắc hạch toán; không thể suy ngay số lượng *actuals* từ tổng doanh thu mà thiếu đơn giá, chiết khấu, trả hàng và thời điểm ghi nhận.

## 7. Checklist nghiệm thu và xử lý sai lệch

Khi kiểm chứng một chu kỳ đồng thuận nhu cầu, có thể dùng bảng sau như tiêu chí chấp nhận:

| Điểm kiểm | Điều kiện PASS | Khi FAIL, ưu tiên truy nguyên |
|---|---|---|
| Dữ liệu chủ | Các SKU, location, customer trong phạm vi đều hợp lệ và đúng mapping | Khóa nguồn, hiệu lực master data, kênh khách hàng, location gốc. |
| Actuals | Đối chiếu lượng và đơn vị với nguồn đã chốt; chênh lệch có giải thích | Đổi đơn vị, giao dịch lặp, trả hàng, cắt kỳ, thiếu hàng. |
| Dự báo | Snapshot đúng thời điểm, cùng grain, cùng đơn vị và cửa sổ đánh giá | Dùng nhầm phiên bản, lấy dự báo sửa sau actual, bỏ sót chuỗi. |
| Sự kiện | Có Event ID, bằng chứng, phạm vi, ngày hiệu lực, tác động ròng, người duyệt | Uplift đã chứa trong baseline; chồng sự kiện; dịch chuyển khách/kênh. |
| Hòa giải tổng | Tổng theo location, theo customer và toàn hệ thống khớp; không cộng cha và con | Công thức tổng hợp, khóa khách hàng, phân rã từ cấp tổng. |
| Bản chốt | Có người phê duyệt, phiên bản/snapshot và thời điểm chốt | Ghi trực tiếp vào bản đã khóa, quyền truy cập, thiếu log thay đổi. |
| Cung ứng | Chênh lệch consensus–constrained có lý do, chủ sở hữu và phương án | Năng lực, tồn kho, nguồn tiếp tế, lịch giao, forecast consumption. |
| Tài chính | Lượng, giá, chiết khấu, đơn vị tiền và kỳ tài chính nhất quán | Sai đơn giá, currency, tax treatment, khác kỳ ghi nhận. |

Một số tình huống dễ gặp:

- **Tổng dự báo gần đúng nhưng sai từng khách hàng:** kiểm tra tỷ trọng phân bổ (*disaggregation*), thay đổi customer hierarchy, trùng sold-to/ship-to và mapping qua kênh.
- **Lịch sử giảm mạnh đúng lúc hết hàng:** phân biệt nhu cầu thật với lượng giao được; đánh dấu *stockout* trước khi cho thuật toán học xu hướng giảm.
- **Consensus tăng bất thường sau chương trình Marketing:** kiểm tra sự kiện đã được mô hình hóa trong baseline chưa, có nhập trùng ở cả cấp tổng và SKU không, và có trừ dịch chuyển nhu cầu không.
- **Lượng đưa sang supply cao hơn consensus:** xem có cộng cả forecast và open sales orders chưa tiêu thụ, khác phạm vi khách hàng, hoặc dùng nhầm phiên bản/kỳ.
- **Sai số báo cáo đẹp bất thường:** kiểm tra snapshot có được chốt trước thời điểm actual phát sinh không và có lọc bỏ các kỳ khó mà không có nguyên tắc thống nhất không.

## 8. Bài tập tự kiểm tra

Giữ nguyên bộ dữ liệu ở mục 5. Trước khi chốt cuộc họp, Marketing sửa tác động khuyến mãi `EV-PROMO-01` từ **+20% xuống +15%** trên baseline `800` thùng của `HCM/KH01`; phần chuyển kênh được xác minh lại từ **−40 xuống −30 thùng** ở `HCM/KH02`. Sự kiện tại `HN/KH01` vẫn **+120 thùng**. Năng lực đáp ứng HCM là `1.250`, HN là `900` thùng; không chuyển hàng giữa hai địa điểm.

**Yêu cầu:** (1) tính consensus mới ở từng phân đoạn và toàn hệ thống; (2) tính thiếu hụt cung ứng theo địa điểm; (3) cho biết vì sao lượng đáp ứng được toàn hệ thống có thể không đổi dù consensus giảm; (4) nêu các nội dung cần cập nhật vào nhật ký phê duyệt.

<details>
<summary>Đáp án tự đối chiếu</summary>

- `HCM/KH01 = 800 + 800 × 15% = 920 thùng`.
- `HCM/KH02 = 400 − 30 = 370 thùng`.
- `HN/KH01 = 600 + 120 = 720 thùng`; `HN/KH02 = 200 thùng`.
- Consensus mới: `920 + 370 + 720 + 200 = 2.210 thùng`, giảm `30 thùng` so với bản `2.240`.
- HCM có nhu cầu `1.290`, giới hạn `1.250` nên thiếu `40`; HN có nhu cầu `920`, giới hạn `900` nên thiếu `20`. Tổng thiếu `60`; tổng lượng đáp ứng được vẫn `1.250 + 900 = 2.150 thùng` vì cả hai địa điểm vẫn vượt năng lực riêng.
- Cần lưu giá trị uplift cũ/mới, điều chỉnh dịch chuyển kênh cũ/mới, bằng chứng, lý do, chủ sở hữu, người duyệt, thời điểm duyệt, phạm vi SKU–location–customer–tuần và phiên bản/snapshot được chốt. Không thay hồi tố snapshot đã dùng để đo FVA.

</details>

## 9. Ghi nhớ và tài liệu tham chiếu

Một kế hoạch nhu cầu có thể kiểm toán cần đi từ **dữ liệu chủ đúng → actuals được đối soát → baseline đúng mốc → tác động sự kiện ròng → consensus có phê duyệt → đối chiếu cung ứng và tài chính → đánh giá FVA sau kỳ**. Mọi bước phải giữ nhất quán hạt dữ liệu, đơn vị, thời gian và phiên bản. Khi số tổng không khớp, ưu tiên kiểm tra nguồn và phép tổng hợp trước khi sửa dự báo bằng tay.

Tài liệu SAP để tra cứu cách cấu hình và tên key figure trong hệ thống thực tế:

1. [SAP Help Portal – Example: Integrated Planning Process with Unified Planning Area](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/bea60e563f3e787fe10000000a441470.html): mô tả luồng demand planning, demand review, supply review trong mô hình tham chiếu.
2. [SAP Help Portal – Key Figures Related to Forecast Error Calculation](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/d5f814d939f34edaa5b061615fc46ebf.html): phân tích sai số theo planning level và độ trễ snapshot, tùy vùng kế hoạch.
3. [SAP Help Portal – Time-Series-Based Forecast Consumption](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/da797ae2bf6246d58abd417f24915d55/aa57378f6f184e7191f31a6afa62dc90.html): tránh tính trùng forecast với đơn bán khi lập kế hoạch cung ứng.
4. [SAP Help Portal – Setting Up a Planning Area for Statistical Forecasting](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/c1fb60cb1e9c49d99ada277ae57e9e6c/3ceb1c04078e498a9e3c39f6f238523f.html): đối chiếu master data, time profile và planning level sử dụng cho dự báo.

**Lưu ý triển khai:** số liệu và mã minh họa trong bài dùng để học cách kiểm chứng nghiệp vụ. Tên chỉ tiêu, phương pháp dự báo, khả năng lập kế hoạch theo khách hàng, logic sự kiện, chức năng snapshot và quy trình phê duyệt phải xác nhận trên phiên bản SAP IBP và planning area đã cấu hình tại doanh nghiệp.
