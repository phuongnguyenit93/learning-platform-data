# Phụ thuộc giữa ngân sách dự án với chi phí vận hành dài hạn

## 1. Vấn đề quản trị: triển khai xong có đồng nghĩa với hết chi phí?

Khi lập kế hoạch triển khai ERP, doanh nghiệp thường dễ nhìn thấy các khoản phải trả trong dự án: khảo sát hiện trạng, lựa chọn giải pháp, tư vấn thiết kế, cấu hình, tùy biến, tích hợp, di chuyển dữ liệu, kiểm thử, đào tạo và chuyển đổi hệ thống. Tuy nhiên, ngay sau go-live, hệ thống bước sang giai đoạn vận hành với các chi phí tiếp tục phát sinh: thuê bao hoặc bảo trì bản quyền, hạ tầng, giám sát tích hợp, hỗ trợ người dùng, sửa dữ liệu, quản trị phân quyền, nâng cấp, kiểm thử hồi quy và thích ứng với thay đổi quy trình.

**Ngân sách triển khai và chi phí vận hành dài hạn có quan hệ nhân quả.** Một phương án giúp giảm chi phí hoặc rút ngắn lịch triển khai hôm nay có thể làm tăng khối lượng công việc, phụ thuộc nhà cung cấp và chi phí bảo trì trong nhiều năm. Ngược lại, đầu tư phù hợp vào chuẩn hóa quy trình, chất lượng dữ liệu, tự động hóa và chuyển giao năng lực có thể làm tăng ngân sách ban đầu nhưng giảm chi phí lặp lại sau go-live.

Trong phạm vi dịch vụ **ERP_IMPLEMENTATION**, cần đánh giá sự phụ thuộc này từ lúc lựa chọn giải pháp, phân tích chênh lệch (*fit-gap*), thiết kế tích hợp và phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu cho đến bàn giao và hỗ trợ vận hành.

Sau bài học, người học có thể:

1. Phân biệt ngân sách theo **giai đoạn dự án** với chi phí theo **vòng đời hệ thống**, tránh nhầm với cách phân loại kế toán.
2. Chỉ ra những quyết định triển khai làm thay đổi tổng chi phí sở hữu (*Total Cost of Ownership – TCO*) và mức chi phí vận hành hằng năm.
3. Lập mô hình so sánh phương án ERP trong nhiều năm, kiểm tra độ nhạy và giải thích vì sao phương án rẻ khi ký hợp đồng có thể đắt hơn sau go-live.
4. Gắn mỗi quyết định thiết kế và thay đổi phạm vi với tác động ngân sách, năng lực nhân sự, chi phí vận hành, hợp đồng và chủ sở hữu tương ứng.

## 2. Hiểu đúng ba góc nhìn về chi phí

| Góc nhìn | Câu hỏi quản trị | Ví dụ trong ERP |
|---|---|---|
| **Ngân sách dự án triển khai** | Cần bao nhiêu tiền và nguồn lực để đưa hệ thống đến mốc nghiệm thu/go-live theo phạm vi đã duyệt? | Tư vấn fit-gap, cấu hình, phát triển tích hợp, chuyển đổi dữ liệu, UAT, đào tạo, cutover. |
| **Ngân sách vận hành thường xuyên** | Khi hệ thống đã đi vào hoạt động, cần duy trì bao nhiêu tiền, người và dịch vụ mỗi tháng hoặc năm? | Thuê bao, hạ tầng, giám sát, quản trị tài khoản, hỗ trợ L1/L2/L3, bảo trì, xử lý sự cố. |
| **Chi phí vòng đời/TCO** | Toàn bộ phương án tiêu tốn bao nhiêu trong một khoảng thời gian xác định, kể cả thay đổi, nâng cấp và kết thúc sử dụng? | Chi phí ban đầu + vận hành + cải tiến/nâng cấp + chuyển đổi khỏi giải pháp khi kết thúc kỳ phân tích. |

**Không đồng nhất các góc nhìn trên với CAPEX/OPEX trong báo cáo kế toán.** Một khoản chi thuộc dự án triển khai không mặc nhiên được ghi nhận là tài sản; chi phí bản quyền, phát triển phần mềm, hạ tầng và dịch vụ có cách ghi nhận tùy hợp đồng, chuẩn mực kế toán và chính sách hiện hành của doanh nghiệp. Đội dự án phải cung cấp bản chất và thời điểm phát sinh để tài chính/kế toán phân loại đúng.

Tương tự, **dòng tiền** không luôn trùng với **chi phí ghi nhận**: doanh nghiệp có thể trả trước phí thuê bao nhiều năm nhưng dịch vụ được sử dụng trong nhiều kỳ. Khi so sánh phương án, cần thống nhất sử dụng dòng tiền hay chi phí kinh tế, và đặt các khoản vào đúng thời điểm phát sinh. Không cộng một khoản trả trước rồi lại cộng nguyên khoản phân bổ hằng năm như hai chi phí độc lập.

### Ba loại chi phí dễ bị bỏ sót

- **Chi phí nội bộ:** giờ công nhân sự nghiệp vụ làm sạch dữ liệu, tham gia UAT, viết quy trình, hỗ trợ người dùng; thời gian nhân sự IT bảo trì hoặc phân tích lỗi; chi phí đào tạo thay thế khi nhân viên nghỉ việc.
- **Chi phí phát sinh theo mức sử dụng:** số người dùng theo vai trò, số giao dịch, dung lượng lưu trữ, môi trường thử nghiệm, số lần gọi API, lưu log, sao lưu và lưu trữ lịch sử theo hợp đồng.
- **Chi phí không đều từng năm:** nâng cấp phiên bản lớn, tái cấu trúc tích hợp, kiểm toán và xử lý lỗ hổng, bổ sung chi nhánh, chuyển đổi nhà cung cấp hoặc trích xuất dữ liệu khi kết thúc hợp đồng.

Chi phí cơ hội do gián đoạn hoặc thời gian thao tác thủ công có thể được phân tích thêm để hiểu giá trị kinh tế, nhưng phải ghi rõ giả định và tránh tính trùng với chi phí nhân sự đã đưa vào mô hình.

## 3. Chuỗi phụ thuộc từ quyết định triển khai đến chi phí tương lai

Quan hệ giữa ngân sách dự án và chi phí vận hành không nhất thiết là “chi nhiều ban đầu thì tiết kiệm về sau”. Tác động phụ thuộc vào **quyết định cụ thể**, quy mô sử dụng, chất lượng triển khai, năng lực đội vận hành và các điều khoản hợp đồng.

~~~text
Lựa chọn giải pháp, phạm vi và thiết kế ERP
                  |
                  v
Quyết định: chuẩn hóa hay tùy biến, kiến trúc tích hợp,
chất lượng dữ liệu, phân quyền, hạ tầng, kiểm thử, đào tạo
                  |
         +--------+---------+
         |                  |
         v                  v
Chi phí / nguồn lực    Độ phức tạp và năng lực
trong dự án            phải duy trì sau go-live
         |                  |
         +--------+---------+
                  |
                  v
Nhu cầu support, nâng cấp, tài nguyên, thay đổi,
khắc phục lỗi, kỹ năng nội bộ và phụ thuộc nhà cung cấp
                  |
                  v
Chi phí vận hành theo năm + chi phí vòng đời (TCO)
                  |
                  v
Phân tích TCO, rủi ro và giá trị để chốt phương án
~~~

### Ma trận tác động thường gặp

| Quyết định triển khai | Tác động đến ngân sách trước go-live | Tác động có thể có sau go-live | Điều cần kiểm chứng |
|---|---|---|---|
| **Chọn giải pháp dạng thuê bao (SaaS) hay triển khai trên hạ tầng do doanh nghiệp quản lý** | Phân bổ khác nhau giữa thiết lập, thuê dịch vụ, hạ tầng và nhân sự kỹ thuật | Phí định kỳ, mức tăng theo người dùng, trách nhiệm vận hành/nâng cấp, chi phí an toàn và kết thúc hợp đồng | Phạm vi dịch vụ bao gồm, cơ chế tăng phí, kiến trúc mạng, SLA, sao lưu, khôi phục và xuất dữ liệu. |
| **Ưu tiên cấu hình chuẩn hay tùy biến sâu** | Tùy biến thường đòi hỏi phân tích, phát triển và kiểm thử bổ sung; cấu hình chuẩn có thể cần đổi quy trình | Mã tùy biến phải bảo trì, đánh giá tương thích và kiểm thử hồi quy qua các đợt nâng cấp | Có thể đáp ứng bằng tính năng chuẩn không? Ai sở hữu mã và nâng cấp? Chi phí theo mỗi lần thay đổi? |
| **Đầu tư làm sạch và chuẩn hóa dữ liệu ngay khi chuyển đổi** | Tăng nguồn lực phân tích, làm sạch, đối soát và xử lý ngoại lệ trước go-live | Có thể giảm lỗi giao dịch, sửa tay, khiếu nại báo cáo và đối soát lặp lại | Tiêu chí chất lượng, tỷ lệ lỗi, chủ dữ liệu, số lượng ngoại lệ và cách xử lý định kỳ. |
| **Thiết kế tích hợp có giám sát, cảnh báo, retry và khả năng đối soát** | Tăng công thiết kế, xây dựng, kiểm thử lỗi và công cụ giám sát | Có thể giảm thời gian tìm nguyên nhân sự cố và chi phí xử lý thủ công, nhưng có thêm phí công cụ/giám sát | Số giao diện, lưu lượng, SLA, tài nguyên log, chủ sở hữu và quy trình hỗ trợ. |
| **Thiết kế phân quyền và phân tách nhiệm vụ (SoD) từ đầu** | Tăng công phân tích vai trò, kiểm thử quyền và phê duyệt ngoại lệ | Có thể giảm số lần cấp quyền sai và chi phí khắc phục; vẫn phải rà soát quyền định kỳ | Mô hình vai trò, chu kỳ review, quy trình cấp/thu hồi quyền, kiểm soát tài khoản đặc quyền. |
| **Cắt giảm kiểm thử liên phòng ban/UAT và đào tạo** | Giảm chi phí trực tiếp và công tham gia trước go-live | Có thể tăng sự cố nghiệp vụ, số vé hỗ trợ, thao tác thủ công và các đợt đào tạo bổ sung | Độ bao phủ luồng đầu cuối, mức độ sẵn sàng người dùng, lỗi nghiêm trọng và kế hoạch hypercare. |
| **Rút ngắn chạy thử cutover hoặc bỏ đối soát** | Tiết kiệm thời gian chuẩn bị trước go-live | Có thể tăng thời gian song song hai hệ thống, downtime, chi phí sửa dữ liệu và kéo dài hỗ trợ tăng cường | Kế hoạch dry-run, tiêu chí go/no-go, kết quả reconciliation, rollback và thời hạn hypercare. |
| **Mua gói hỗ trợ thấp hoặc không chuyển giao đủ năng lực** | Giảm phí dịch vụ/chuyển giao ban đầu | Có thể tăng phụ thuộc nhà cung cấp, chi phí hỗ trợ theo giờ, thời gian khôi phục và tải công việc của IT | Ranh giới L1/L2/L3, giờ hỗ trợ, thời gian phản hồi/khôi phục và tài liệu bàn giao. |

Không nên kết luận rằng mọi khoản đầu tư “phòng ngừa” đều có lợi. Chẳng hạn, mua một nền tảng giám sát đắt tiền cho hai giao diện ít giao dịch có thể không kinh tế. Cần so **chi phí bổ sung** với **chi phí và rủi ro thực tế có thể giảm** trong cùng phạm vi và thời gian.

## 4. Xây mô hình tổng chi phí sở hữu nhiều năm

TCO là công cụ để nhìn thấy chi phí sẽ tiếp tục phát sinh sau khi dự án được nghiệm thu. Trước khi tính, cần thống nhất các tham số:

1. **Phạm vi so sánh:** cùng số công ty, chi nhánh, quy trình, phân hệ, người dùng, giao diện, dữ liệu và yêu cầu mức dịch vụ. Nếu phạm vi hoặc chất lượng khác nhau, chỉ so tổng tiền là chưa đủ.
2. **Kỳ phân tích:** thường chọn một số năm phù hợp chu kỳ hợp đồng và dự kiến sử dụng ERP, ví dụ 3–5 năm; có thể dài hơn nếu hợp đồng hoặc kiến trúc đòi hỏi.
3. **Đơn vị, giá và thời điểm:** VND hay ngoại tệ; giá gồm/chưa gồm thuế; năm cơ sở; thời điểm trả trước hay thanh toán cuối kỳ; tỷ giá và tăng phí theo năm nếu có.
4. **Kịch bản:** số người dùng, số giao dịch, dung lượng, chi phí nhân sự, số lần nâng cấp, tần suất cải tiến, rủi ro và phương án thay thế.
5. **Ranh giới chi phí:** phân biệt chi phí chắc chắn, dự phòng theo sự kiện và chi phí rủi ro ước tính; không cộng trùng cùng một khoản qua các nhóm.

### Công thức cơ bản

Với kỳ phân tích từ năm 0 đến năm H:

\[
\text{TCO}_{H} = C_0 + \sum_{t=1}^{H}(O_t + M_t + E_t) + X_H
\]

Trong đó:

- **C₀:** chi phí một lần được đưa vào mô hình tại thời điểm khởi đầu (ví dụ triển khai, chuyển đổi, đào tạo, phần chi trước go-live); không gộp các khoản đã tính vào năm 1.
- **Oₜ:** chi phí duy trì năm t như thuê bao, hạ tầng, nhân sự hỗ trợ, vận hành tích hợp, giám sát, sao lưu.
- **Mₜ:** chi phí thay đổi/nâng cấp dự kiến trong năm t: bổ sung phân hệ, bảo trì tùy biến, kiểm thử hồi quy, mở rộng tích hợp hoặc quy trình.
- **Eₜ:** phần chi phí rủi ro ước tính được mô hình hóa riêng, nếu sử dụng; cần chú thích xác suất, tác động và tránh cộng trùng với dự phòng đã đưa vào C₀/Oₜ/Mₜ.
- **Xₕ:** chi phí kết thúc kỳ phân tích nếu có, như xuất và chuyển dữ liệu, ngừng sử dụng, thay đổi nhà cung cấp; chỉ đưa vào nếu phù hợp kịch bản và chưa nằm trong khoản khác.

Nếu dùng chiết khấu để so sánh dòng tiền theo thời điểm, có thể tính **giá trị hiện tại của chi phí (PV cost)**:

\[
\text{PV cost} = C_0 + \sum_{t=1}^{H}
\frac{O_t + M_t + E_t}{(1+r)^t}
+ \frac{X_H}{(1+r)^H}
\]

Ở đây **r** là tỷ lệ chiết khấu phù hợp với đơn vị tiền tệ, mức giá và giả định dòng tiền. Không lấy tỷ lệ này tùy tiện hoặc trộn dòng tiền danh nghĩa với tỷ lệ chiết khấu thực mà không điều chỉnh. Nếu các lợi ích ERP giữa phương án khác nhau, nên đánh giá thêm dòng tiền lợi ích và rủi ro, thay vì chọn phương án có PV cost thấp nhất bằng mọi giá.

### Đơn giá khác gì tổng chi phí?

Giả sử phí ERP là 120.000 VND/người dùng/tháng thì phí danh nghĩa cho 100 người dùng trong 12 tháng là 144.000.000 VND. Nhưng kết quả thay đổi nếu hợp đồng có mức tối thiểu, các loại người dùng khác nhau, phí kích hoạt, phụ phí môi trường, giới hạn dung lượng hoặc đơn giá tăng theo bậc. Do đó, mô hình cần dựa vào **cơ chế tính phí thực tế**, không chỉ dùng đơn giá quảng cáo.

## 5. Ví dụ định lượng: dự án rẻ hơn nhưng vận hành đắt hơn

Một doanh nghiệp đang so sánh hai cách triển khai ERP có **phạm vi chức năng, mức dịch vụ và lợi ích dự kiến giả định là tương đương**:

- **Phương án A – giảm chi phí khởi tạo:** đẩy nhanh cấu hình theo hiện trạng, giữ nhiều công đoạn đối soát và xử lý ngoại lệ thủ công; phát sinh hỗ trợ và thay đổi định kỳ cao hơn.
- **Phương án B – đầu tư ban đầu vào chuẩn hóa:** dành thêm công cho dữ liệu, tích hợp, kiểm thử và chuyển giao; giả định giảm tải hỗ trợ và chi phí duy trì trong những năm sau.

Các số sau **chỉ là dữ liệu học tập**, đơn vị **tỷ VND**, không phải báo giá của bất kỳ nhà cung cấp nào. Năm 0 là thời điểm đầu tư triển khai; năm 1 đến năm 3 là các năm vận hành sau go-live. Mọi khoản đã tính là chi phí phát sinh theo từng kỳ, không có chi phí chuyển đổi cuối kỳ; phần chi phí vận hành đã bao gồm các thay đổi dự kiến và không tính lại ở một cột khác.

| Khoản chi | Phương án A | Phương án B | Chênh lệch B − A |
|---|---:|---:|---:|
| **Năm 0 – đầu tư triển khai** | 3,00 | 4,20 | +1,20 |
| **Năm 1 – vận hành** | 2,10 | 1,45 | −0,65 |
| **Năm 2 – vận hành** | 2,30 | 1,55 | −0,75 |
| **Năm 3 – vận hành** | 2,50 | 1,65 | −0,85 |
| **TCO ba năm vận hành, gồm năm 0** | **9,90** | **8,85** | **−1,05** |

**Diễn giải:** Nếu chỉ xét ngân sách năm 0, A tiết kiệm 1,20 tỷ VND. Nhưng trong ba năm vận hành, B tiết kiệm tổng cộng 2,25 tỷ VND so với A. Vì vậy, **B có TCO thấp hơn 1,05 tỷ VND** trong phạm vi giả định.

Diễn biến cộng dồn cho thấy thời điểm đảo chiều:

| Mốc | A – cộng dồn (tỷ VND) | B – cộng dồn (tỷ VND) | Phương án có tổng chi phí thấp hơn tại mốc |
|---|---:|---:|---|
| Sau năm 0 | 3,00 | 4,20 | A, ít hơn 1,20 |
| Hết năm 1 | 5,10 | 5,65 | A, ít hơn 0,55 |
| Hết năm 2 | 7,40 | 7,20 | B, ít hơn 0,20 |
| Hết năm 3 | 9,90 | 8,85 | B, ít hơn 1,05 |

Với **r = 10%/năm**, giả định các khoản vận hành trả **cuối năm** và đầu tư năm 0 trả ngay, giá trị hiện tại của chi phí là:

\[
\begin{aligned}
PV_A &= 3{,}00 + \frac{2{,}10}{1{,}10}
+ \frac{2{,}30}{1{,}10^2}
+ \frac{2{,}50}{1{,}10^3}
\approx 8{,}69\\
PV_B &= 4{,}20 + \frac{1{,}45}{1{,}10}
+ \frac{1{,}55}{1{,}10^2}
+ \frac{1{,}65}{1{,}10^3}
\approx 8{,}04
\end{aligned}
\]

Theo chiết khấu minh họa này, B thấp hơn A khoảng **0,65 tỷ VND theo giá trị hiện tại**. Giá trị hiện tại của riêng chi phí là công cụ so sánh, **không phải lợi nhuận ròng hoặc ROI**.

### Độ nhạy: kết luận có thể đổi khi giả định thay đổi

Nếu chi phí vận hành của B **cao hơn 25% so với toàn bộ các giá trị đã dự báo** trong ba năm (chẳng hạn do phí dịch vụ, số người dùng hoặc nhu cầu hỗ trợ vượt dự kiến), còn A giữ nguyên:

\[
\text{TCO}_{B,\,+25\%} = 4{,}20 + 1{,}25 \times
(1{,}45 + 1{,}55 + 1{,}65)
= 10{,}0125\text{ tỷ VND}
\]

Lúc này B **đắt hơn A khoảng 0,11 tỷ VND** theo tổng chi phí không chiết khấu. Đây là một kịch bản kiểm tra khả năng chịu biến động, không phải dự báo rằng B chắc chắn tăng phí 25%. Nó cho thấy kết luận có thể đổi khi chi phí vận hành không đạt mức đã kỳ vọng.

**Ngưỡng hòa vốn về chi phí vận hành** của B trong ví dụ này: vì B đầu tư năm 0 nhiều hơn A 1,20 tỷ, tổng vận hành ba năm của B chỉ được phép tăng tối đa từ 4,65 lên 5,70 tỷ để TCO không vượt A. Tức phần vận hành của B có khoảng dư 1,05 tỷ, tương đương **22,6%** so với dự báo cơ sở 4,65 tỷ. Phép tính này dùng TCO không chiết khấu và giả định chi phí A không đổi.

Do đó, khi trình phương án cho Ban chỉ đạo, không chỉ đưa một con số TCO mà cần nêu **giả định nào làm thay đổi quyết định**: số người dùng, đơn giá gia hạn, tăng trưởng giao dịch, lưu trữ, số lần nâng cấp, năng lực hỗ trợ nội bộ hay nhu cầu tùy biến sau go-live.

## 6. Lập ngân sách theo hai đường song song: đầu tư dự án và năng lực vận hành

Ngân sách dự án ERP nên có **hai lớp theo dõi đồng thời**:

1. **Chi phí để đạt mốc triển khai:** từng hạng mục được duyệt, người chịu trách nhiệm, ngày phát sinh và quỹ dự phòng rủi ro triển khai.
2. **Chi phí phát sinh khi giải pháp đi vào vận hành:** ai trả, hợp đồng nào, từ ngày nào, mức tiêu thụ nào, nhân sự và công cụ nào phải sẵn sàng; ước tính ít nhất cho kỳ kế hoạch vận hành tiếp theo.

### Bản đồ bàn giao chi phí theo giai đoạn

| Mốc triển khai | Phần ngân sách dự án phải xét | Phần chi phí dài hạn cần xác nhận trước khi chốt |
|---|---|---|
| **Lựa chọn giải pháp** | Phí triển khai, triển vọng tăng phạm vi, tích hợp và di chuyển dữ liệu | Tầng thuê bao, quyền nâng cấp, cách định giá người dùng/giao dịch, SLA, điều kiện chấm dứt và xuất dữ liệu. |
| **Fit-gap và thiết kế to-be** | Công khảo sát, tái thiết kế quy trình, cấu hình, tùy biến được chấp thuận | Độ phức tạp quy trình sau triển khai, năng lực quản trị thay đổi, phần tùy biến cần bảo trì và kiểm thử hồi quy. |
| **Tích hợp và phân quyền** | Công phát triển API, môi trường, bảo mật và kiểm thử | Giám sát interface, lưu log, xử lý retry, chứng chỉ, kiểm soát truy cập định kỳ, công cụ bảo mật. |
| **Di chuyển và đối soát dữ liệu** | Làm sạch, mapping, tải thử, xử lý ngoại lệ, xác nhận số dư và dữ liệu chuẩn | Quy trình quản trị dữ liệu chủ, đối soát định kỳ, lưu lịch sử, sửa lỗi và hỗ trợ thay đổi dữ liệu. |
| **UAT và đào tạo** | Thời gian người dùng chủ chốt, kiểm thử đầu cuối, tài liệu, môi trường thử nghiệm | Tải hỗ trợ dự kiến, đào tạo người dùng mới, duy trì tài liệu và phân quyền quản trị. |
| **Cutover và go-live** | Chạy thử, chuyển đổi thật, rollback, thời gian chạy song song và hypercare | Thời điểm bắt đầu thuê bao, bàn giao hợp đồng hỗ trợ, trực vận hành và chi phí xử lý tồn đọng. |
| **Kết thúc hypercare** | Xác nhận phần việc/chi phí dự án còn mở và điều kiện nghiệm thu | Ngân sách BAU (*business as usual*), SLA, danh mục ứng dụng, nhân sự L1/L2/L3, trách nhiệm vận hành thường kỳ. |

**Đường ranh ngân sách ở go-live phải được viết rõ.** Ví dụ, một sự cố xuất hiện trong thời gian hypercare có thể thuộc phạm vi sửa lỗi được bảo hành; yêu cầu thay đổi nghiệp vụ mới lại có thể bị tính phí bổ sung. Nếu không ghi ranh giới, cùng một công việc có thể được tính vào cả gói triển khai và hợp đồng hỗ trợ, hoặc không đơn vị nào chịu trách nhiệm.

### Định mức nhân sự cũng là chi phí dài hạn

Không nên chỉ hỏi “bao nhiêu nhân sự trong dự án?” mà phải xác định ai đảm nhiệm sau bàn giao:

| Năng lực phải duy trì | Công việc định kỳ | Rủi ro nếu không phân bổ nguồn lực |
|---|---|---|
| **Chủ quy trình và key user** | Hỗ trợ nghiệp vụ, xác nhận thay đổi, truyền thông, cập nhật tài liệu | Yêu cầu không có người chốt, thời gian xử lý kéo dài, tăng thao tác ngoại lệ. |
| **Quản trị dữ liệu** | Kiểm tra dữ liệu chủ, xử lý trùng, đối soát và phân tích lỗi chất lượng | Sai lệch báo cáo, giao dịch lỗi, sửa tay lặp lại. |
| **Đội ứng dụng ERP** | Vận hành chức năng, cấu hình, quản lý release, phân tích ticket | Phụ thuộc toàn bộ vào bên tư vấn, phát sinh phí theo giờ. |
| **Đội tích hợp và hạ tầng** | Theo dõi API, batch job, môi trường, backup/restore, hiệu năng | Sự cố tích hợp kéo dài, dữ liệu không đồng bộ, khó phục hồi. |
| **An toàn thông tin và kiểm soát** | Cấp/thu hồi quyền, rà SoD, tài khoản đặc quyền, xử lý lỗ hổng | Quyền sai, không đạt yêu cầu kiểm toán hoặc kiểm soát. |
| **Nhà cung cấp hoặc đối tác hỗ trợ** | Sửa lỗi theo SLA, nâng cấp, chuyển giao tri thức, xử lý sự cố phức tạp | Không xác định được thời gian đáp ứng, chi phí hỗ trợ ngoài gói tăng. |

Nguồn lực nội bộ **không phải bằng 0 chỉ vì không phát sinh hóa đơn mới**. Nếu tính giờ công trong TCO, phải có đơn giá nội bộ hoặc phương pháp phân bổ nhất quán; tránh cộng lại toàn bộ lương đã tính ở nơi khác nếu đang dùng mô hình chi phí tăng thêm (*incremental cost*).

## 7. Kiểm soát phạm vi và thay đổi bằng tác động nhiều năm

Mỗi yêu cầu thay đổi (*change request – CR*) có thể làm tăng chi phí dự án, vận hành hoặc cả hai. Do đó, phiếu CR không nên chỉ hiển thị “chi phí xây thêm” mà cần một **bảng tác động vòng đời**.

Ví dụ, đối tác đề nghị viết tùy biến cho chức năng phê duyệt đơn hàng. Ngoài 180 triệu VND công phát triển giả định, dự án cần xác nhận:

- Bảo trì và hỗ trợ tùy biến có nằm trong hợp đồng hay tính riêng mỗi năm?
- Mỗi đợt nâng cấp ERP có yêu cầu sửa mã và kiểm thử hồi quy bao nhiêu giờ?
- Có thêm license, công cụ workflow, môi trường hoặc người vận hành riêng không?
- Ai cập nhật ma trận phân quyền, quy tắc SoD và kịch bản UAT khi quy trình đổi?
- Có thể đáp ứng phần lớn yêu cầu bằng cấu hình chuẩn hoặc thay đổi quy trình không?
- Nếu doanh nghiệp ngừng sử dụng tùy biến, cần bao nhiêu công chuyển đổi dữ liệu và tài liệu?

### Mẫu bảng đánh giá CR

| Trường | Nội dung phải ghi |
|---|---|
| **Mã CR, phạm vi và lý do** | Nhu cầu, quy trình/phân hệ liên quan, hệ thống nguồn/đích, mức bắt buộc. |
| **Phương án so sánh** | Cấu hình chuẩn, thay đổi quy trình, tùy biến, tích hợp ngoài hoặc hoãn. |
| **Tăng/giảm ngân sách triển khai** | Phí nhà cung cấp, giờ công nội bộ, kiểm thử, đào tạo, dữ liệu, thời gian dự án. |
| **Tăng/giảm chi phí vận hành** | Thuê bao, hỗ trợ, bảo trì, nhân lực, tích hợp, lưu trữ, nâng cấp và kiểm soát. |
| **TCO theo kỳ phân tích** | Chênh lệch TCO/PV cost so với đường cơ sở, kèm giả định. |
| **Rủi ro và phụ thuộc** | Hiệu năng, bảo mật, SoD, chất lượng dữ liệu, người dùng, khả năng nâng cấp và lịch. |
| **Chủ sở hữu và thẩm quyền** | Chủ quy trình/dữ liệu/IT đánh giá; người duyệt ngân sách theo ngưỡng ủy quyền. |
| **Điều kiện chấp thuận** | Bằng chứng thử nghiệm, phạm vi bàn giao, cập nhật hợp đồng, ngân sách BAU và người hỗ trợ. |

Một quyết định được phê duyệt khi **đồng thời có khả năng cấp vốn triển khai và khả năng duy trì vận hành**. Nếu chỉ đủ tiền để viết tính năng nhưng không đủ người hỗ trợ và bảo trì, phải thu hẹp phạm vi, thay thiết kế hoặc trình cấp có thẩm quyền xem xét.

## 8. Điều khoản hợp đồng tạo ra chi phí vận hành trong tương lai

Hợp đồng ERP và phụ lục hỗ trợ có thể quyết định một phần lớn TCO. Các nhóm mua sắm, IT, tài chính, pháp chế và chủ quy trình cần cùng xác nhận trước khi ký hoặc gia hạn.

| Nhóm điều khoản | Câu hỏi cần làm rõ | Rủi ro tài chính nếu bỏ qua |
|---|---|---|
| **Quyền sử dụng** | Cấp phép theo named user, concurrent user, thiết bị, vai trò hay giao dịch? Có mức tối thiểu, cách true-up hoặc giảm số lượng không? | Trả phí cho tài khoản không dùng, chi phí tăng bất ngờ khi mở rộng. |
| **Giá gia hạn và tiền tệ** | Có điều chỉnh giá, chỉ số tăng giá, giới hạn tăng, tỷ giá hoặc điều kiện gia hạn tự động không? | Dự báo chi phí nhiều năm thấp hơn thực tế; rủi ro tỷ giá. |
| **Hạ tầng và môi trường** | Ai trả phí lưu trữ, backup, môi trường dev/test/UAT, đường truyền và khả năng khôi phục? | Chi phí ngoài hợp đồng chính, thiếu nguồn lực khi cần test hoặc rollback. |
| **Tích hợp và API** | Hạn mức request, phí kết nối, công cụ trung gian, hỗ trợ thay đổi giao diện, SLA với hệ thống khác? | Phí sử dụng tăng theo giao dịch, chi phí sửa lỗi tích hợp cao. |
| **Bảo trì và nâng cấp** | Có bao gồm bản vá, nâng cấp phiên bản, chỉnh tùy biến và kiểm thử tương thích không? | Khó nâng cấp hoặc phát sinh dự án phụ mỗi lần nâng phiên bản. |
| **Hỗ trợ sau go-live** | Hypercare kéo dài bao lâu, lỗi nào nằm trong bảo hành, kênh support và cách tính phí ngoài gói? | Tranh chấp phạm vi; trả phí hỗ trợ khẩn cấp ngoài dự toán. |
| **SLA và trách nhiệm vận hành** | Chỉ tiêu sẵn sàng, phản hồi, khôi phục, RTO/RPO, bồi hoàn/credit và phạm vi loại trừ ra sao? | Thời gian gián đoạn và chi phí khắc phục không có người chịu trách nhiệm rõ. |
| **Dữ liệu và rời nhà cung cấp** | Quyền sở hữu dữ liệu, định dạng xuất, phí trích xuất, trợ giúp chuyển đổi, thời hạn giữ/xóa dữ liệu? | Chi phí thoát hệ thống cao, phụ thuộc công nghệ hoặc nhà cung cấp. |

Không xem điều khoản “có hỗ trợ 24/7” là đủ: phải hỏi **hỗ trợ loại sự cố nào, bằng ngôn ngữ nào, trong giờ nào, thời hạn phản hồi/khắc phục ra sao và khi nào phải trả thêm phí**. Tương tự, phí subscription thấp chưa bao gồm mọi hạng mục hạ tầng, nhân sự và tích hợp.

## 9. Quản trị số liệu và trách nhiệm phê duyệt

### Mỗi khoản chi cần có hai chủ sở hữu

Đối với hạng mục có tác động kéo dài qua go-live, nên có:

- **Chủ sở hữu quyết định kỹ thuật/nghiệp vụ:** xác nhận nhu cầu, thiết kế, rủi ro và tiêu chí chấp nhận.
- **Chủ sở hữu ngân sách tương ứng:** xác nhận nguồn tiền và kế hoạch chi cho giai đoạn triển khai cũng như vận hành thường xuyên.

Hai vai trò có thể nằm ở các bộ phận khác nhau. Quản lý dự án điều phối tổng hợp; tài chính kiểm tra phương pháp và phê duyệt ngân sách theo thẩm quyền; chủ quy trình, chủ dữ liệu và IT xác nhận mô hình nhu cầu; mua sắm/pháp chế rà soát điều khoản hợp đồng. **Phê duyệt một CR kỹ thuật không tự động đồng nghĩa với phê duyệt ngân sách hoạt động trong các năm sau.**

### Thiết lập baseline, forecast và actual

Tối thiểu nên có ba loại số liệu:

| Loại | Ý nghĩa | Cách sử dụng |
|---|---|---|
| **Baseline** | Ngân sách/kịch bản được duyệt tại thời điểm xác định; có mã phiên bản và giả định | Làm gốc so sánh cho CR và đo chênh lệch. |
| **Forecast** | Dự báo mới theo chi phí đã ký, lịch triển khai, số người dùng thực tế, nhu cầu vận hành | Cập nhật định kỳ, thể hiện chi phí còn lại để hoàn thành và tổng chi phí dự kiến. |
| **Actual** | Chi phí thực tế ghi nhận hoặc dòng tiền đã trả theo phương pháp báo cáo | Đối chiếu với baseline/forecast, phát hiện lệch giá, lệch khối lượng, lệch thời điểm. |

Không dùng số đã chi thấp để kết luận tiết kiệm khi các hạng mục chưa đến hạn thanh toán. Phân tích chênh lệch cần tách **giá/đơn giá**, **khối lượng sử dụng**, **phạm vi**, **tiến độ**, **tỷ giá** và **chuyển nhóm chi phí**. Ví dụ, phí dự án giảm vì chuyển việc đào tạo sang đội BAU không có nghĩa TCO giảm.

### Các chỉ số nên theo dõi

| Chỉ số | Mục đích | Lưu ý |
|---|---|---|
| **Run-rate vận hành/tháng hoặc năm** | Phản ánh chi phí duy trì đều đặn khi hệ thống ổn định | Tách phí lặp lại và chi phí bất thường như nâng cấp lớn. |
| **Chi phí trên người dùng hoạt động** | Theo dõi hiệu quả sử dụng thuê bao, support và quản trị | Định nghĩa “hoạt động” thống nhất; không dùng đơn độc khi độ phức tạp người dùng khác nhau. |
| **Chi phí trên giao dịch** | Theo dõi tác động tăng trưởng vận hành và tích hợp | Chọn loại giao dịch có ý nghĩa và kiểm tra độ tăng lưu lượng. |
| **Số lỗi/ticket và giờ xử lý sau go-live** | Ước tính tải support và chất lượng vận hành | Phân biệt lỗi sản phẩm, lỗi dữ liệu, vấn đề đào tạo và yêu cầu cải tiến. |
| **Giờ công đối soát/sửa dữ liệu định kỳ** | Đo gánh nặng do chất lượng dữ liệu và thiết kế tích hợp | Tìm nguyên nhân, không chỉ tối ưu thời gian sửa tay. |
| **TCO dự báo so với TCO baseline** | Phát hiện các cam kết dài hạn tăng từ CR, hợp đồng hoặc mở rộng | Cùng kỳ phân tích, giá và phạm vi; ghi rõ tác động thay đổi giả định. |

## 10. Những lỗi lập kế hoạch thường gặp

**Lỗi 1: Chỉ so báo giá triển khai.** Hai nhà cung cấp có thể cung cấp mức giá dự án khác nhau nhưng phí duy trì, số người dùng được cấp và trách nhiệm nâng cấp khác hẳn. Khắc phục bằng bảng phạm vi tương đương và TCO theo cùng kỳ.

**Lỗi 2: Chỉ ghi nhận tiền trả bên ngoài.** Giờ công làm sạch dữ liệu, hỗ trợ nghiệp vụ và vận hành ứng dụng có thể chiếm đáng kể năng lực nội bộ. Khắc phục bằng dự báo FTE/giờ công, vai trò, đơn giá hoặc phương pháp phân bổ nhất quán.

**Lỗi 3: Lấy dự phòng dự án để che nhu cầu BAU.** Dự phòng xử lý bất định triển khai không phải ngân sách bảo trì thường xuyên. Phải cấp nguồn tài chính rõ cho hợp đồng và nhân sự vận hành sau khi dự án kết thúc.

**Lỗi 4: Không nhận diện chi phí chạy song song.** Trong cutover, doanh nghiệp có thể phải duy trì ERP cũ, ERP mới, nhiều môi trường và đội hỗ trợ cùng lúc. Cần dự báo số tháng chồng lắp và điều kiện tắt hệ thống cũ.

**Lỗi 5: Tính trùng chi phí.** Chẳng hạn phí vận hành trong gói thuê bao đã bao gồm sao lưu nhưng mô hình lại tính thêm toàn bộ phí sao lưu đó; hoặc đưa chi phí hỗ trợ đối tác vào cả O và M. Mỗi dòng phải có nguồn bằng chứng và quy tắc phân nhóm.

**Lỗi 6: Chuyển rủi ro thành “tiết kiệm” không có chứng cứ.** Giả định ít ticket hơn sau đào tạo hoặc ít lỗi sau làm sạch dữ liệu cần được đo bằng số liệu chạy thử, pilot, kinh nghiệm hệ thống hiện tại hoặc kịch bản có xác suất. Mọi lợi ích chưa xác minh nên được trình bày là giả định.

**Lỗi 7: Không dự trù thay đổi sau go-live.** Quy trình, chính sách quản trị, mô hình kinh doanh, nhân sự và hệ thống liên quan đều có thể thay đổi. Chi phí duy trì ERP phải chứa năng lực đánh giá, triển khai, kiểm thử và truyền thông các thay đổi được duyệt.

## 11. Bài tập ứng dụng

### Đề bài

Doanh nghiệp đang trình duyệt ngân sách cho một dự án ERP. Hai phương án có phạm vi chức năng tương đương trong ví dụ:

- **A:** triển khai 3,00 tỷ VND; vận hành các năm 1, 2, 3 lần lượt 2,10; 2,30; 2,50 tỷ VND.
- **B:** triển khai 4,20 tỷ VND; vận hành các năm 1, 2, 3 lần lượt 1,45; 1,55; 1,65 tỷ VND.
- Giả định không có chi phí thoát hệ thống ở cuối kỳ và mọi chi phí đã được phân nhóm duy nhất.

Hãy giải thích cho Ban chỉ đạo:

1. Nếu giới hạn vốn chi trong năm 0 là 3,50 tỷ VND, phương án nào đáp ứng giới hạn đó? Quyết định lựa chọn ERP có thể dừng ở đây không?
2. Tính TCO đến hết năm 3, chênh lệch và năm mà B bắt đầu có tổng chi phí cộng dồn thấp hơn A.
3. Nếu chi phí vận hành thực tế của B cao hơn 25% so với dự báo trong cả ba năm, điều gì xảy ra với kết luận TCO?
4. Liệt kê ít nhất năm căn cứ cần kiểm tra trước khi tin rằng B thực sự có chi phí vận hành thấp hơn.
5. Cần giao cho ai trách nhiệm bảo đảm các chi phí vận hành đã được tính vào kế hoạch ngân sách sau go-live?

### Gợi ý tự đối chiếu

1. **A** đáp ứng giới hạn chi năm 0 (3,00 ≤ 3,50); **B** vượt 0,70 tỷ, nên cần giải quyết hạn mức/tiến độ dòng tiền hoặc cơ chế cấp vốn nếu B được đánh giá có hiệu quả vòng đời tốt hơn. Không tự bỏ qua giới hạn được phê duyệt.
2. TCO A **9,90**, B **8,85**, nên B thấp hơn **1,05 tỷ VND**. Từ hết **năm 2**, B có chi phí cộng dồn thấp hơn A.
3. Với B tăng 25% toàn bộ vận hành, TCO B là **10,0125 tỷ VND**, cao hơn A **0,1125 tỷ VND**; phân tích độ nhạy có thể làm đảo lựa chọn về chi phí.
4. Có thể kiểm tra bảng số người dùng và gói license, cam kết tăng phí gia hạn, năng lực support nội bộ, tần suất/tải tích hợp, SLA, phí lưu trữ/log, chi phí nâng cấp/tùy biến, kết quả kiểm thử lỗi và chất lượng dữ liệu.
5. Cần phối hợp **người chịu trách nhiệm vận hành ERP**, chủ ngân sách IT hoặc nghiệp vụ theo phân quyền, tài chính, mua sắm và PM để giao nguồn lực, xác nhận hợp đồng/hạn mức và bàn giao rõ trước khi kết thúc dự án. Không giao hết cho nhà tư vấn bên ngoài nếu doanh nghiệp vẫn phải sở hữu vận hành.

## 12. Checklist trước khi phê duyệt phương án ERP

Trước khi ký hợp đồng, khóa thiết kế, phê duyệt CR lớn hoặc cho phép go-live, đội dự án cần kiểm tra:

- [ ] Đã thống nhất phạm vi, mốc thời gian, đơn vị tiền tệ và phương pháp tính chi phí giữa các phương án.
- [ ] Có mô hình **ngân sách triển khai** và **TCO nhiều năm** với nguồn số liệu, giả định và phiên bản rõ ràng.
- [ ] Đã tính hoặc ghi rõ ngoại lệ đối với phí license, hạ tầng, tích hợp, giám sát, bảo trì, nâng cấp, dữ liệu, an ninh, hỗ trợ và đào tạo tiếp diễn.
- [ ] Đã ước tính công nội bộ, năng lực BAU, thời gian chạy song song hệ thống và ranh giới hypercare/bảo hành.
- [ ] Đã đánh giá tác động chi phí sau go-live của từng tùy biến, thay đổi dữ liệu, quyền và kết nối quan trọng.
- [ ] Đã đọc điều khoản gia hạn, điều chỉnh giá, SLA, trách nhiệm backup, hỗ trợ, quyền dữ liệu và phí chấm dứt hợp đồng.
- [ ] Có ít nhất một phân tích độ nhạy với tăng trưởng người dùng, mức tăng phí hoặc chi phí support khác dự kiến.
- [ ] Đã xác nhận chủ sở hữu ngân sách vận hành và nguồn tiền cho ít nhất kỳ lập ngân sách tiếp theo, theo quy định doanh nghiệp.
- [ ] Các phê duyệt về phạm vi, ngân sách và kiểm soát bắt buộc được thực hiện bởi người đủ thẩm quyền và có bằng chứng.
- [ ] Có phương án đối chiếu **baseline – forecast – actual** sau go-live để cập nhật TCO, phát hiện sớm khoản phát sinh và điều chỉnh nguồn lực.

## Kết luận

Ngân sách triển khai ERP chỉ cho biết **giá để đưa hệ thống vào sử dụng**. Chi phí vận hành dài hạn cho biết **giá để duy trì, bảo vệ, thay đổi và khai thác hệ thống qua nhiều năm**. Quyết định chuẩn hóa hay tùy biến, mức đầu tư vào dữ liệu, tích hợp, phân quyền, kiểm thử, đào tạo và lựa chọn hợp đồng có thể làm thay đổi cả hai. Vì vậy, quản trị ngân sách ERP hiệu quả cần so sánh **chi phí vòng đời theo cùng phạm vi**, kiểm tra các giả định nhạy cảm và chuyển giao rõ trách nhiệm tài chính, kỹ thuật, nghiệp vụ từ dự án sang vận hành.
