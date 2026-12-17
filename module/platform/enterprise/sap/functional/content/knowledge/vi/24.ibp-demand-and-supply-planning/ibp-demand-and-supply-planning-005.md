# Kiểm tra nguồn cung, lead time, tồn kho mục tiêu và mức phục vụ trong phương án được mô hình hỗ trợ

> **Chương:** Kế hoạch cung cầu  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa mua hàng, sản xuất, bán hàng, logistics, tài chính và kiểm soát chi phí khi cần xác định sai lệch.

## 1. Mục tiêu và bối cảnh

Sau bài này, người học có thể:

1. Giải thích vì sao một phương án cân đối cung cầu do mô hình gợi ý vẫn phải được kiểm chứng trước khi chuyển thành quyết định mua, sản xuất hoặc điều chuyển hàng.
2. Đối chiếu **nguồn cung khả thi**, **lead time**, **tồn kho mục tiêu** và **mức phục vụ** ở cùng sản phẩm, địa điểm, kỳ kế hoạch và phiên bản dữ liệu.
3. Tính tồn kho dự kiến theo thời gian, phát hiện thiếu hàng hoặc vi phạm mức tồn mục tiêu, đồng thời phân biệt chỉ số phục vụ dự kiến với cam kết giao hàng thực tế.
4. Chạy thử các tình huống thay đổi nhu cầu, chậm cung ứng; ghi nhận giả định, nguyên nhân sai lệch và quyết định xử lý có thể truy vết.

Trong SAP Integrated Business Planning (**SAP IBP**), các quá trình lập kế hoạch nhu cầu, nguồn cung, tồn kho và đáp ứng đơn hàng có thể tạo ra một hoặc nhiều phương án dựa trên dữ liệu đầu vào, ràng buộc và thuật toán đã cấu hình. Một phương án có thể được tạo bằng heuristic, tối ưu hóa, dự báo hoặc tính toán theo quy tắc, tùy phạm vi triển khai. **Kết quả mô hình là đề xuất kế hoạch**, chưa chứng minh rằng năng lực cung ứng, ngày nhận hàng và mức phục vụ đều khả thi trên hệ thống thực thi.

Vai trò của chuyên viên SAP Functional là kiểm tra tính đúng đắn của dữ liệu và logic nghiệp vụ, giải thích ngoại lệ, đối chiếu với các chứng từ ở hệ thống thực thi như SAP S/4HANA và xác định điều kiện để phương án được chấp nhận. Tên planning area, key figure, ứng dụng và quyền chạy thuật toán khác nhau theo cấu hình hoặc giấy phép của từng doanh nghiệp; khi thao tác phải dùng định nghĩa thực tế trên hệ thống đang học.

## 2. Hiểu đúng bốn đối tượng cần kiểm tra

| Đối tượng | Câu hỏi nghiệp vụ | Bằng chứng tối thiểu cần kiểm tra |
|---|---|---|
| **Nguồn cung (supply)** | Ai cung cấp, từ đâu, sản lượng bao nhiêu, khi nào khả dụng? | Nguồn cung hợp lệ, đơn hàng đang mở, tồn có thể sử dụng, lịch sản xuất, năng lực, vật tư đầu vào, tuyến vận chuyển, giới hạn lô. |
| **Lead time** | Nếu quyết định bổ sung hôm nay, ngày sớm nhất có thể nhận và sử dụng là khi nào? | Thời gian mua/sản xuất, kiểm tra chất lượng, vận chuyển, lịch làm việc, thời điểm cắt đơn và kỳ đóng băng. |
| **Tồn kho mục tiêu** | Kế hoạch cần duy trì bao nhiêu tồn ở từng kỳ để chịu được biến động? | Tồn đầu kỳ, tồn dự kiến, safety stock/target stock theo thời gian, chính sách tồn, hạn dùng hoặc phân loại tồn. |
| **Mức phục vụ (service level)** | Nhu cầu nào được đáp ứng đủ và đúng hạn, xác suất không thiếu hàng là bao nhiêu? | Nhu cầu theo kỳ và ưu tiên, lượng đáp ứng đúng hạn, backlog/shortage, mục tiêu SLA, định nghĩa chỉ tiêu và giả định biến động. |

Không dùng một con số thay thế cho đối tượng khác. Ví dụ, **tồn kho dự kiến dương** không đồng nghĩa **đạt tồn kho mục tiêu**; **đủ tổng cung cả tháng** không đồng nghĩa **giao đủ hàng trong từng tuần**; và **mức phục vụ dự kiến 100% theo một forecast duy nhất** không đồng nghĩa cam kết thực tế sẽ đạt 100%.

## 3. Chuẩn bị dữ liệu và thống nhất phạm vi kiểm chứng

Trước khi đánh giá một phương án, chốt chung các chiều dữ liệu sau:

- **Phạm vi:** sản phẩm/SKU, nhà máy hoặc kho (location), nhà cung cấp hoặc nguồn sản xuất, khách hàng/nhóm ưu tiên nếu có; xác định luồng liên kho để tránh cộng trùng tồn và lượng vận chuyển đang đi đường.
- **Thời gian:** ngày chốt dữ liệu, time zone, chu kỳ ngày/tuần, chân trời lập kế hoạch, ngày mở đầu kỳ, ngày dự kiến nhận và quy tắc phân bổ các sự kiện vào kỳ.
- **Phiên bản:** baseline, phiên bản mô phỏng, lần chạy thuật toán, phiên bản dự báo và giả định đã khóa. Không đối chiếu đầu ra của lần chạy A với tồn hoặc đơn hàng của lần chạy B mà không nêu rõ khác biệt.
- **Đơn vị:** đơn vị cơ sở, đơn vị mua/bán, tỷ lệ quy đổi, quy cách đóng gói, số lượng tối thiểu (MOQ) và bước đặt hàng; kiểm tra cả giá trị số và đơn vị tính.
- **Trạng thái:** lượng tồn được phép sử dụng, đơn mua/sản xuất đã xác nhận, đơn dự kiến do mô hình đề xuất, yêu cầu phân bổ/đơn bán đang mở, đơn quá hạn và lượng hàng bị giữ kiểm định.

### Đầu vào cần đối chiếu

| Nhóm dữ liệu | Ví dụ trường hoặc thông tin | Vấn đề dễ xảy ra |
|---|---|---|
| Dữ liệu chủ | Product–location, source of supply, production resource, sourcing ratio, lead time, lot size, calendars | Nguồn cung hết hiệu lực, lịch nghỉ không cập nhật, lead time sai hoặc thiếu tuyến vận chuyển. |
| Cầu | Dự báo theo kỳ, đơn bán, nhu cầu phụ thuộc, chiến dịch, mức ưu tiên | Cộng trùng forecast và đơn bán khi cơ chế consumption chưa rõ. |
| Cung đã có | Tồn mở đầu, purchase order, production order, stock transport order, inbound delivery, lịch nhận | Đếm trùng giữa đơn hàng và lịch nhận; đơn đã trễ nhưng vẫn được tính đúng hạn. |
| Cung do mô hình đề nghị | Planned order, planned receipt, ngày bắt đầu/kết thúc, nguồn được chọn | Đề xuất nằm trong lead time, ngoài năng lực, trước ngày cho phép thay đổi hoặc chưa được phát hành. |
| Chính sách tồn và phục vụ | Safety stock, target inventory, mục tiêu service level, quy tắc phân bổ | Nhầm tồn mục tiêu với tồn thực có; nhầm chỉ số phục vụ theo lượng với xác suất không thiếu hàng. |

Tồn tại kho phải được phân loại đúng: hàng kiểm định, phong tỏa, hư hỏng, hết hạn hoặc đã dành riêng cho đơn khác thường không được tự động coi là hàng sẵn sàng bán. Với dữ liệu tích hợp, kiểm tra thời điểm đồng bộ SAP IBP ↔ SAP S/4HANA hoặc hệ thống liên quan trước khi kết luận một lượng cung là khả dụng.

## 4. Quy trình kiểm chứng theo năm lớp

### Lớp 1 — Kiểm tra nguồn cung thực sự khả thi

Với từng dòng cung do mô hình đề nghị, xác nhận:

1. **Nguồn hợp lệ:** nhà cung cấp, nhà máy hoặc tuyến điều chuyển có hiệu lực cho SKU, location và ngày kế hoạch; không dùng một nguồn đã khóa hoặc hết hạn.
2. **Khả năng đáp ứng:** năng lực theo kỳ, nguyên liệu, nhân công, máy, kho, phương tiện, lịch nghỉ, giới hạn inbound/outbound và phân bổ cho sản phẩm khác. Đặc biệt, không kiểm tra năng lực của riêng một SKU nếu nhiều SKU cùng dùng nguồn lực.
3. **Ràng buộc số lượng:** MOQ, bội số lô, sản lượng tối thiểu/tối đa, thời gian chuyển đổi dây chuyền và các giới hạn nguồn cung bắt buộc.
4. **Độ chắc chắn:** tách số lượng đã xác nhận từ chứng từ thực thi (**firm/confirmed**) với số lượng mô hình chỉ **đề xuất (planned/proposed)**. Một planned receipt chưa được xác nhận không thể được xem như hàng chắc chắn đã đến.
5. **Tính nhất quán mạng cung ứng:** nếu mô hình đề nghị chuyển 500 đơn vị từ kho A sang B thì phải còn đủ lượng có thể xuất tại A sau khi trừ các nhu cầu đã dành và phải có năng lực vận chuyển/nhận hàng ở B.

Ví dụ: mô hình đề nghị nhận 800 sản phẩm trong tuần 3, trong khi nguồn cung chỉ có thể giao 650 sản phẩm mỗi tuần. Phương án vi phạm năng lực ít nhất 150 sản phẩm; việc tổng cung cả tháng vẫn đủ không giải quyết được vi phạm theo tuần. Cần phân kỳ, đổi nguồn, tăng ca hoặc chứng minh năng lực bổ sung trước khi chấp nhận.

### Lớp 2 — Kiểm tra lead time theo lịch thực tế

Một lead time đầu cuối có thể bao gồm **thời gian xử lý yêu cầu/đơn mua + chờ sản xuất hoặc mua hàng + vận chuyển + nhận hàng/kiểm định**. Với hàng sản xuất nội bộ, thay bằng các công đoạn chuẩn bị, sản xuất, kiểm định và chuyển kho phù hợp. Một số công đoạn diễn ra song song; chỉ cộng các khoảng thời gian khi đó thực sự là các công đoạn nối tiếp, hoặc dùng đường găng của mạng hoạt động.

Cho một dòng cung mới, kiểm tra quan hệ:

```text
Ngày bắt đầu/đặt hàng khả thi
    + lead time tính theo lịch áp dụng
    <= ngày hàng phải khả dụng cho nhu cầu
```

Phải dùng ngày thực tế và lịch làm việc, không chỉ trừ hai con số tuần. Nếu ngày đặt hàng rơi sau giờ cắt đơn hoặc gặp ngày nghỉ, ngày sẵn sàng nhận có thể lùi sang kỳ tiếp theo. Phân biệt **ngày nhà cung cấp giao**, **ngày kho nhận** và **ngày hàng khả dụng sau kiểm định**. Kiểm tra cả khoảng thời gian bị khóa thay đổi (*planning time fence/frozen horizon*): đề xuất tự động trong giai đoạn này có thể cần xử lý ngoại lệ hoặc phê duyệt.

Đơn đang mở phải được kiểm tra ngày hẹn mới nhất và số lượng còn mở. Không mặc định rằng ngày giao trên đơn mua cũ còn đáng tin khi nhà cung cấp đã báo trễ. Trường hợp muốn dùng **expedite**, phải có bằng chứng về lead time rút ngắn, chi phí, năng lực và sự chấp thuận; mô hình không tự biến lead time chuẩn thành lead time khẩn cấp.

### Lớp 3 — Đối chiếu tồn kho dự kiến với tồn kho mục tiêu

Trong mô hình đơn giản theo kỳ, giả sử hàng nhận trong kỳ được phép dùng để đáp ứng nhu cầu của kỳ đó, tính:

\[
PAB_t = PAB_{t-1} + R_t^{confirmed} + R_t^{feasible\_planned} - D_t
\]

Trong đó:

- \(PAB_t\): tồn kho dự kiến cuối kỳ (*projected available balance*); giá trị âm trong bài toán cho phép backlog là tín hiệu nhu cầu chưa được đáp ứng, không phải tồn kho vật lý âm.
- \(R_t^{confirmed}\): lượng nhận đã xác nhận, khả dụng đúng thời điểm.
- \(R_t^{feasible\_planned}\): lượng nhận do mô hình đề nghị **đã vượt qua kiểm tra** nguồn cung, lead time và năng lực.
- \(D_t\): nhu cầu cần phục vụ ở kỳ \(t\), theo quy tắc tiêu thụ forecast/đơn hàng đã thống nhất.

Lượng thiếu so với mức tồn mục tiêu cuối kỳ \(Target_t\) được minh họa bằng:

\[
Gap_t = \max(0, Target_t - PAB_t)
\]

Ví dụ \(PAB_t=150\), \(Target_t=200\) thì có **50 đơn vị thiếu so với mục tiêu**, nhưng nếu mọi nhu cầu kỳ đó vẫn được phục vụ thì **chưa có 50 đơn vị thiếu giao khách**. Ngược lại, nếu \(PAB_t=-50\), cần điều tra 50 đơn vị nhu cầu chưa được đáp ứng và 250 đơn vị chênh lệch so với mục tiêu 200. Trong mô hình có lost sales, backorder, phân bổ nhiều mức ưu tiên hoặc hàng về giữa kỳ, cần công thức chi tiết hơn, không dùng duy nhất số tồn cuối kỳ để khẳng định phục vụ đúng hạn.

**Safety stock**, tồn tối thiểu, tồn mục tiêu và mức tối đa là các tham số có ý nghĩa khác nhau. Tùy thiết kế SAP IBP, target inventory có thể thay đổi theo kỳ và được tính từ độ biến động cầu, độ bất định cung, thời gian bổ sung cùng mức phục vụ mục tiêu. Không tự kết luận “giữ 200 đơn vị là bảo đảm service level 95%” nếu chưa có mô hình và dữ liệu thống kê hỗ trợ.

### Lớp 4 — Kiểm tra mức phục vụ bằng đúng định nghĩa

Các chỉ tiêu thông dụng gồm:

| Chỉ tiêu | Cách hiểu và sử dụng | Cảnh báo khi diễn giải |
|---|---|---|
| **Fill rate** | Tỷ lệ số lượng nhu cầu được phục vụ ngay hoặc trong cửa sổ cam kết đã định: `số lượng đáp ứng / số lượng yêu cầu`. | Phải xác định đơn vị, kỳ, thời điểm giao; không suy ra chỉ từ số tồn cuối kỳ. |
| **Cycle service level (CSL)** | Xác suất không xảy ra thiếu hàng trong một chu kỳ bổ sung, theo giả định xác suất của mô hình. | Khác fill rate; không suy CSL 95% từ một đường dự báo deterministic. |
| **On-time delivery / OTIF** | Tỷ lệ đơn/dòng đơn được giao đúng hạn; OTIF còn yêu cầu đủ số lượng theo định nghĩa công ty. | Phụ thuộc ngày hứa và chứng từ giao thực tế, không chỉ kế hoạch supply. |
| **Backlog/shortage** | Lượng nhu cầu đến hạn chưa được đáp ứng. | Cần tách backorder được chuyển kỳ sau với lost sales bị mất. |

Ví dụ, nếu mục tiêu là **CSL 95%**, một phép xấp xỉ rất đơn giản khi nhu cầu trong lead time có phân phối chuẩn và chưa xét các bất định khác là:

\[
Safety\ Stock \approx z_{0.95}\,\sigma_{demand\ during\ lead\ time}
\]

Với \(z_{0.95}\approx 1{,}645\) và độ lệch chuẩn nhu cầu trong lead time giả định là 120 đơn vị, safety stock xấp xỉ 197,4 đơn vị; quy tắc làm tròn có thể đặt 200. Đây **chỉ là ví dụ kiểm tra ý nghĩa chính sách**, không phải công thức chung cho mọi mô hình SAP IBP. Muốn xác nhận mức phục vụ mục tiêu phải dùng dữ liệu biến động thực, lead time và cấu hình chính sách hiện hành, đồng thời kiểm tra mô phỏng nhiều kịch bản.

### Lớp 5 — Đối chiếu phương án mô hình với khả năng thực thi

Trên SAP IBP, có thể so sánh các key figure về nhu cầu, tồn, receipt, thiếu hàng và ràng buộc trong planning view hoặc công cụ lập kế hoạch đã cấu hình. Sau đó đối chiếu với hệ thống thực thi:

- **Mua hàng:** nguồn cung, lịch giao, đơn mua và xác nhận của nhà cung cấp. Đơn đề nghị phát hành chỉ trở thành cam kết khi đã qua quy trình mua hàng tương ứng.
- **Sản xuất:** công suất dây chuyền, lịch làm việc, BOM/nguyên liệu, lệnh và tiến độ sản xuất; tránh cho rằng kế hoạch thành phẩm khả thi khi nguyên liệu đang thiếu.
- **Bán hàng và logistics:** đơn bán, phân bổ, ngày cam kết, tồn có thể dùng, điều chuyển liên kho, hàng đang vận chuyển và ngày kho đích thực nhận.
- **Tài chính/kiểm soát chi phí:** tác động của tăng ca, mua khẩn cấp, vận tải nhanh, chi phí lưu kho hoặc hủy hàng đến quyết định; khi có sai khác về giá trị hoặc chi phí, truy lại chứng từ và bút toán liên quan. Số lượng trong IBP không tự bảo đảm giá trị tồn kho hoặc bút toán trong ERP khớp nhau.

Một phương án chỉ được coi là **khả thi có điều kiện** khi giả định đầu vào, nguồn lực, ngày nhận hàng và cách xử lý ngoại lệ đều được xác nhận. Cần phê duyệt theo quy trình doanh nghiệp trước khi chuyển quyết định sang hệ thống thực thi.

## 5. Ví dụ xuyên suốt: kiểm tra một phương án nhận hàng trong bốn tuần

**Tình huống giả định.** Kho phân phối `HCM-DC` lập kế hoạch cho thành phẩm `FG-100`, đơn vị tính là **chiếc**, bốn kỳ liên tiếp `W1` đến `W4`. Dữ liệu trong bảng là **dữ liệu học tập minh họa**, không phải kết quả trích xuất từ một tenant SAP.

Giả định bắt buộc:

- Đầu `W1` có **600 chiếc tồn thực sự khả dụng**; không có tồn bị khóa hoặc phân bổ chưa tính.
- Nhu cầu được phục vụ trong từng tuần; hàng receipt của tuần có thể được sử dụng trước nhu cầu tuần đó. Trong dự án thật, cần kiểm tra ngày trong tuần.
- Mục tiêu kiểm tra là **tồn cuối mỗi tuần không dưới 200 chiếc**; không dùng con số này để tự suy ra CSL hay OTIF.
- Lead time đầu cuối cho **đơn cung mới thông thường là 2 tuần**: nếu có thể phát hành trong `W1` thì sớm nhất khả dụng tại `W3`; phát hành trong `W2` thì sớm nhất tại `W4`, giả sử lịch và giờ cắt đơn cho phép.
- Nguồn cung đang xét có giới hạn **tối đa 650 chiếc nhận từ nguồn này trong mỗi tuần**. Các receipt đã xác nhận cũng được tính vào giới hạn đó. Giả sử chưa có ràng buộc MOQ/lô bổ sung.
- Hai receipt `W1`, `W2` đã có xác nhận; receipt `W3`, `W4` là **đề xuất mô hình**, chỉ được đưa vào phương án sau khi xác minh nguồn, năng lực và ngày phát hành.

| Chỉ tiêu (chiếc) | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|
| Tồn đầu kỳ | 600 | 300 | 150 | 250 |
| Nhu cầu dự báo | 400 | 450 | 500 | 480 |
| Receipt đã xác nhận | 100 | 300 | 0 | 0 |
| Receipt mô hình đề xuất | 0 | 0 | 600 | 500 |
| **Tồn dự kiến cuối kỳ** | **300** | **150** | **250** | **270** |
| Mục tiêu cuối kỳ | 200 | 200 | 200 | 200 |
| **Thiếu so với mục tiêu** | **0** | **50** | **0** | **0** |

**Kiểm tra tính toán:**

```text
W1: 600 + 100 +   0 - 400 = 300
W2: 300 + 300 +   0 - 450 = 150
W3: 150 +   0 + 600 - 500 = 250
W4: 250 +   0 + 500 - 480 = 270
```

**Kết luận theo từng điều kiện:**

1. **Nguồn cung:** receipt đề xuất `W3 = 600`, `W4 = 500` đều không vượt giới hạn 650 chiếc/tuần. Kết luận này mới kiểm tra được một ràng buộc; vẫn cần xác minh năng lực được chia sẻ, nguyên liệu và nguồn hợp lệ.
2. **Lead time:** 600 chiếc về `W3` phải có lệnh phù hợp phát hành kịp trong `W1`; 500 chiếc về `W4` cần phát hành kịp trong `W2`. Nếu đã ở cuối `W1` sau cut-off, receipt `W3` có thể không còn khả thi.
3. **Tồn kho:** `W2` kết thúc với 150 chiếc, **thấp hơn mục tiêu 50 chiếc**. Phương án chưa đạt chính sách tồn kho trong toàn bộ chân trời, dù không có tồn dự kiến âm trong kịch bản cơ sở.
4. **Mức phục vụ:** theo giả định forecast đúng bằng nhu cầu thực và receipt đến trước lúc tiêu thụ, không có thiếu lượng hàng để bán trong bốn tuần, nên **fill rate dự kiến theo số lượng có thể đạt 100% trong kịch bản cơ sở**. Điều này không chứng minh CSL 95% hoặc OTIF thực tế; phải kiểm tra biến động và thời điểm giao.

**Hành động đối với W2:** lượng 50 chiếc cần để đạt mục tiêu `W2` không thể được bổ sung bằng một **đơn mới theo lead time chuẩn 2 tuần phát hành ở W1**. Chuyên viên có thể đề nghị nguồn hàng đã có sẵn ở kho khác, đổi lịch receipt đã xác nhận, hoặc nhận khẩn 50 chiếc với chứng cứ rút ngắn lead time. Nếu không có phương án khả thi, ghi nhận ngoại lệ “dưới tồn mục tiêu 50 chiếc trong W2” và xin phê duyệt chấp nhận rủi ro. Không được tự ý sửa lead time trong dữ liệu chủ chỉ để mô hình hiện kết quả đẹp.

### 5.1. Phân tích kịch bản do mô hình hỗ trợ

Để đánh giá độ bền kế hoạch, lưu một bản baseline rồi mô phỏng thay đổi trong phiên bản riêng. Hai phép thử dưới đây giữ nguyên các giả định không được nêu là thay đổi.

**Kịch bản A — Nhu cầu W2 tăng thêm 200 chiếc.** Nhu cầu `W2` từ 450 lên **650**. Trước khi nhận hàng mới, tồn sau `W1` là 300 chiếc; receipt xác nhận `W2` là 300 chiếc, tổng có thể đáp ứng ngay là **600 chiếc**. Khi đó:

```text
Nhu cầu W2 mới                     650 chiếc
Hàng khả dụng W2                   600 chiếc
Thiếu phục vụ ngay W2               50 chiếc
Fill rate W2 = 600 / 650           92,31%
PAB thuần cuối W2 = 300+300-650    -50 chiếc
Gap với mục tiêu 200               250 chiếc
```

Trong cách mô hình hóa **backorder**, tồn dự kiến thuần `-50` biểu thị 50 chiếc chưa giao. Nếu receipt W3 = 600 và W4 = 500 vẫn khả thi, cần dùng một phần cung W3 trả backlog; cân đối thuần cuối W3 là `-50 + 600 - 500 = 50`, cuối W4 là `50 + 500 - 480 = 70`. Cả hai vẫn dưới mục tiêu 200. Nếu doanh nghiệp hạch toán nhu cầu mất bán (*lost sales*) thay vì backlog, số liệu tương lai phải tính lại theo chính sách đó; không coi tồn âm là tồn thực tế.

Muốn đạt **mục tiêu tồn 200 ngay cuối W2** trong kịch bản A phải có thêm `200 - (-50) = 250` chiếc **khả dụng trong W2**, không chỉ 50 chiếc để tránh thiếu bán. Giới hạn nguồn 650/tuần một mình không loại trừ 250 chiếc bổ sung (300 + 250 = 550), nhưng lead time chuẩn không cho phép lệnh mới đến kịp; vẫn phải chứng minh nguồn hàng có sẵn hoặc khả năng expedite thật sự.

**Kịch bản B — Receipt dự kiến 600 chiếc ở W3 bị lùi sang W4.** Nếu giữ nguyên nhu cầu cơ sở và chưa có cung thay thế, `W3` chỉ có 150 chiếc đầu kỳ cho 500 chiếc nhu cầu: PAB cuối W3 = `150 - 500 = -350`, tức rủi ro thiếu **350 chiếc** đúng kỳ. Hơn nữa, nếu dồn cả receipt trễ 600 chiếc và receipt vốn có ở W4 là 500 chiếc về W4 từ cùng nguồn, tổng **1.100 chiếc** vượt giới hạn 650 chiếc/tuần. Không được chỉ kéo ngày trên bảng rồi kết luận kế hoạch đã khắc phục; phải chạy lại cân đối với ràng buộc năng lực và thứ tự ưu tiên khách hàng.

| Kịch bản | Phát hiện chính | Điều cần xác minh trước khi chọn |
|---|---|---|
| Cơ sở | W2 dưới tồn mục tiêu 50 chiếc; không thiếu bán theo forecast | Nguồn receipt W3/W4, ngày phát hành, rủi ro tồn W2. |
| A: cầu W2 +200 | Thiếu phục vụ ngay 50 chiếc; fill rate W2 khoảng 92,31% | Khả năng bổ sung trong W2; ưu tiên khách; chi phí và chấp thuận xử lý khẩn. |
| B: cung W3 trễ | W3 thiếu 350 chiếc; nguy cơ dồn 1.100 chiếc về W4 | Chia nguồn, đổi thứ tự sản xuất/giao, năng lực và lịch nhận mới. |

Điểm quan trọng của mô hình hỗ trợ là **so sánh có kiểm soát**: lưu thay đổi đầu vào, chạy lại, đối chiếu KPI và giải thích nguyên nhân. Không chọn phương án chỉ vì một chỉ số (ví dụ tổng cung) tốt lên trong khi lead time, khả năng giao đúng hạn hoặc chi phí trở nên không chấp nhận được.

## 6. Thao tác kiểm chứng trong quy trình SAP Functional

Một cách làm có thể áp dụng khi doanh nghiệp dùng SAP IBP và hệ thống thực thi SAP:

1. **Chốt baseline.** Ghi planning area/version, SKU, location, đơn vị, kỳ, thời điểm cập nhật dữ liệu và lần chạy thuật toán. Khóa hoặc sao chép phiên bản để so sánh; không ghi đè dữ liệu gốc khi đang thử tình huống.
2. **Đọc các key figure và định nghĩa.** Xác nhận key figure biểu diễn forecast, demand đã trừ forecast consumption, confirmed receipt, proposed receipt, projected inventory, backlog, safety stock/target stock và service KPI. Kiểm tra phép tổng hợp theo thời gian: tồn cuối kỳ thường không được cộng như lưu lượng receipt.
3. **Rà dữ liệu nguồn.** Đối chiếu sản phẩm/địa điểm, source of supply, công suất, lịch, lead time, lot size, đơn mở và mức tồn khả dụng. Gắn cờ dữ liệu bị lỗi, thiếu hiệu lực, không đồng bộ hoặc lượng cung đang bị tính trùng.
4. **Tái tính thời gian và lượng.** Với từng receipt dự kiến, kiểm tra ngày phát hành sớm nhất, ngày khả dụng, giới hạn năng lực; tính PAB và gap mục tiêu theo từng kỳ. Dùng dữ liệu ngày để kiểm tra các khoảng rủi ro bị ẩn trong bucket tuần.
5. **Đánh giá mức phục vụ.** Xác định công thức và phạm vi KPI được sử dụng. So sánh nhu cầu đến hạn, lượng sẵn sàng phục vụ, backlog, khách ưu tiên và mục tiêu. Với chỉ tiêu xác suất như CSL, kiểm tra giả định biến động và logic tồn an toàn.
6. **Mô phỏng phương án sửa.** Thử dời receipt, đổi nguồn, điều chuyển kho, thay đổi lượng bổ sung hoặc cân đối lại cầu theo ưu tiên. Rà lead time, năng lực, tồn và phục vụ **sau mỗi thay đổi**; kèm tác động chi phí nếu chọn mua/vận chuyển khẩn.
7. **Xác nhận và bàn giao.** So sánh với chứng từ mua hàng, sản xuất, bán hàng, kho và logistics ở SAP S/4HANA (nếu tích hợp). Đề nghị người có thẩm quyền phê duyệt ngoại lệ; chỉ chuyển kế hoạch sang thực thi khi có quy trình và quyền tương ứng, rồi theo dõi sai khác giữa kế hoạch và thực tế.

Sơ đồ quyết định có thể dùng trong buổi kiểm chứng:

```mermaid
flowchart TD
    A[Chốt dữ liệu và phiên bản kế hoạch] --> B[Kiểm tra nguồn, năng lực và lead time]
    B --> C{Receipt có khả thi?}
    C -- Không --> D[Sửa nguồn, lượng hoặc ngày và mô phỏng lại]
    D --> B
    C -- Có --> E[Tính tồn dự kiến và mức phục vụ]
    E --> F{Đạt chỉ tiêu và chính sách?}
    F -- Không --> G[Phân tích ngoại lệ và phương án xử lý]
    G --> B
    F -- Có --> H[Đối chiếu chứng từ, chi phí và phê duyệt]
```

## 7. Tiêu chí chấp nhận và hồ sơ đối chiếu

| Nội dung | Điều kiện được coi là đạt | Cách ghi nhận khi chưa đạt |
|---|---|---|
| Dữ liệu đầu vào | Đúng SKU/location/đơn vị/kỳ, cùng cut-off và version; nguồn giao dịch khớp với kỳ đồng bộ | Nêu trường sai, chứng từ tham chiếu, chủ sở hữu dữ liệu và tác động. |
| Nguồn cung | Nguồn hợp lệ; lượng không vượt ràng buộc sau khi tính tất cả nhu cầu chung | Số lượng/kỳ vượt; phương án chia nguồn hoặc tăng năng lực. |
| Lead time | Ngày hàng khả dụng không sau ngày nhu cầu và không xâm phạm kỳ khóa khi chưa được chấp thuận | Receipt nào trễ, bao nhiêu ngày/tuần, lý do và cách xử lý. |
| Tồn mục tiêu | Không có kỳ vi phạm theo chính sách đã duyệt, hoặc ngoại lệ được phê duyệt rõ | Gap từng kỳ; lý do không thể bổ sung kịp; người duyệt. |
| Mức phục vụ | KPI theo đúng định nghĩa và đạt ngưỡng kỳ/khách hàng yêu cầu trong kịch bản được duyệt | Đơn/kỳ/nhóm ưu tiên bị ảnh hưởng; mức thiếu, backlog hoặc rủi ro xác suất. |
| Khả năng thực thi | Đã đối chiếu đơn, lịch giao, năng lực và điều kiện vận hành; tác động chi phí được xem xét | Dòng kế hoạch nào vẫn là đề xuất; điều kiện cần trước khi phát hành. |

**Ví dụ biên bản một ngoại lệ:**

```text
SKU/Location: FG-100 / HCM-DC
Version: Baseline (ghi đúng ID phiên bản khi thao tác thật)
Kỳ: W2                   Target stock: 200 chiếc
PAB cuối kỳ: 150 chiếc    Gap: 50 chiếc
Nguyên nhân: Lead time chuẩn 2 tuần; không thể tạo receipt mới
             trong W2 bằng lệnh phát hành ở W1.
Tác động: Dưới tồn mục tiêu; chưa thiếu bán ở kịch bản cơ sở.
Phương án: Xác nhận nguồn hàng sẵn có / expedite hợp lệ;
           nếu không, trình duyệt ngoại lệ tồn mục tiêu W2.
Chủ sở hữu: Supply planner + Procurement/Logistics
Bằng chứng: Version, thời điểm chạy, lịch nguồn cung, đơn đang mở,
            kết quả mô phỏng và người phê duyệt.
```

Một hồ sơ đầy đủ nên lưu cả **đầu vào**, **phương án trước/sau**, **thời điểm tính toán**, **KPI**, **nguồn chứng từ**, **quyết định** và **người chịu trách nhiệm**. Nhờ đó, nếu lượng thực nhận, tồn kho, chi phí hoặc OTIF sau vận hành lệch kế hoạch, chuyên viên có thể truy từ chứng từ về giả định đã dùng thay vì sửa trực tiếp các con số để che sai lệch.

## 8. Những lỗi cần phát hiện trước khi duyệt kế hoạch

- **Cộng tổng tháng thay cho kiểm theo tuần/ngày:** tổng cung đủ nhưng có kỳ giao trễ, dẫn đến thiếu hàng dù tồn cuối tháng dương.
- **Coi proposed receipt là firm receipt:** mô hình gợi ý cung, nhưng đơn chưa được xác nhận hoặc chưa được phát hành.
- **Bỏ qua giờ cắt đơn, lịch và thời gian kiểm định:** hàng nhận đúng tuần trên bảng nhưng không khả dụng trước khi khách cần.
- **Cộng trùng cung hoặc cầu:** purchase order xuất hiện đồng thời trong inbound delivery; forecast không được tiêu thụ đúng bởi đơn bán.
- **Dùng sai tồn:** tính cả tồn bị phong tỏa, kiểm định, đã phân bổ, hoặc bỏ qua hạn dùng và chất lượng.
- **Nhầm tồn mục tiêu với thiếu giao:** thấp hơn target 50 chiếc chưa đồng nghĩa khách hàng bị thiếu 50 chiếc.
- **Nhầm fill rate với CSL/OTIF:** chỉ số 100% ở một kịch bản deterministic không chứng minh xác suất không thiếu hàng hoặc khả năng giao đúng hẹn từng đơn.
- **Bỏ qua năng lực chung và hậu quả dây chuyền:** tăng receipt của một SKU làm nguồn lực hoặc kho khác vượt giới hạn.
- **Đổi giả định âm thầm:** sửa lead time, target hoặc ngày nhận để đạt KPI mà không có chứng cứ và lịch sử phiên bản.

## 9. Tự đối chiếu sau bài học

Hãy dùng bảng ở mục 5 và tự trả lời trước khi xem gợi ý:

1. Vì sao `W2` có tồn cuối kỳ dương mà phương án vẫn chưa đạt mọi yêu cầu?
2. Nếu chỉ được phát hành đơn mới trong `W1` với lead time chuẩn 2 tuần, có thể dùng nó để bổ sung 50 chiếc cho `W2` không?
3. Trong kịch bản A, số 50 chiếc thiếu phục vụ ngay và số 250 chiếc thiếu so với mục tiêu có mâu thuẫn không?

**Gợi ý kiểm tra:** (1) Tồn `W2 = 150` thấp hơn mục tiêu `200` đúng 50 chiếc. (2) Không; nhận hàng sớm nhất ở `W3` theo giả định, trừ khi có phương án cấp hàng khác được chứng minh. (3) Không; 50 chiếc là nhu cầu chưa được đáp ứng ngay, còn 250 chiếc là lượng cần bổ sung để sau khi phục vụ toàn bộ cầu vẫn giữ được tồn cuối kỳ 200 chiếc.

**Điểm cần mang sang thực hành:** với mọi phương án mô hình hỗ trợ, chỉ kết luận “đáp ứng cung cầu” sau khi đã thống nhất phiên bản và thời gian, chứng minh receipt khả thi theo nguồn–năng lực–lead time, kiểm tra PAB so với tồn mục tiêu, tính KPI phục vụ theo định nghĩa đúng và đối chiếu các quyết định với dữ liệu thực thi của SAP.
