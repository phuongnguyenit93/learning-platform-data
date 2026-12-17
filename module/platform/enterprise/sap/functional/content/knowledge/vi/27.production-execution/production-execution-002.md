# Kiểm tra cấu trúc vật tư, công đoạn và dữ liệu chi phí được sao chép vào lệnh

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong **thực hiện sản xuất** trên SAP, một **lệnh sản xuất** (*production order*) xác định sản phẩm cần làm, số lượng, thời gian, nguyên vật liệu cần cấp, các công đoạn cần thực hiện và chi phí dự kiến. Khi tạo lệnh, hệ thống có thể lấy dữ liệu từ **định mức nguyên vật liệu (BOM)**, **quy trình công nghệ (routing)**, **trung tâm làm việc (work center)**, **phiên bản sản xuất (production version)** và cấu hình kế toán chi phí. Sau khi lệnh được tạo, người dùng có thể điều chỉnh một số thành phần tùy trạng thái, quyền và thiết lập hệ thống.

Điểm kiểm soát cốt lõi là: **dữ liệu trong lệnh sản xuất là dữ liệu nghiệp vụ tại một thời điểm và phạm vi xác định**, không nhất thiết bằng dữ liệu chủ đang hiển thị ở hiện tại. Hơn nữa, **số lượng vật tư/công đoạn có thể được sao chép hoặc tính từ dữ liệu chủ**, trong khi **chi phí kế hoạch của lệnh thường được tính từ số lượng, hoạt động, quy tắc định giá và tỷ lệ chi phí**; không có nghĩa mọi đơn giá được chép nguyên từ BOM hoặc routing.

Bài học thuộc mô-đun **SAP_FUNCTIONAL**, trong đó người học cấu hình và kiểm chứng quy trình nghiệp vụ về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trường hợp này tập trung vào luồng **SAP PP – MM – CO**, có liên quan tới **FI** khi phát sinh chứng từ vật tư và kế toán.

Học xong, người học có thể:

1. Truy vết BOM, routing, work center và production version đã được chọn cho một lệnh.
2. Đối chiếu **thành phần dự kiến** với BOM, **công đoạn trong lệnh** với routing, kể cả các trường hợp sai khác có lý do hợp lệ.
3. Kiểm chứng cơ sở tính **chi phí vật liệu, chi phí hoạt động, gia công ngoài và chi phí chung** của lệnh.
4. Phân biệt **chi phí kế hoạch**, **chi phí thực tế**, **giá thành chuẩn của vật tư** và **chênh lệch sau sản xuất**.
5. Lập biên bản sai lệch có bằng chứng, xác định nguyên nhân và hướng xử lý mà không làm mất lịch sử lệnh.

## 2. Dữ liệu chủ và dữ liệu được tạo trong lệnh

Một lệnh sản xuất rời rạc thường liên quan đến các đối tượng sau:

| Đối tượng nguồn | Cung cấp gì? | Dấu vết cần tìm trong lệnh |
|---|---|---|
| **Material master** | Mã vật tư, nhà máy, đơn vị đo, trạng thái, dữ liệu MRP, dữ liệu định giá | Vật tư thành phẩm, đơn vị lệnh, nhà máy, đơn vị chuyển đổi, thông tin định giá có liên quan |
| **BOM (Bill of Material)** | Cấu phần nguyên vật liệu, lượng sử dụng, đơn vị đo, mục thay thế, phần trăm hao hụt, lượng cố định | Các dòng **component**, lượng yêu cầu, ngày cần vật tư, kho dự kiến, phương thức cấp phát, reservation |
| **Routing / task list** | Danh sách công đoạn, trình tự, work center, thời gian chuẩn, control key, quan hệ công đoạn | Các dòng **operation**, số công đoạn, work center, thời gian dự kiến, thông số xác nhận và tính chi phí |
| **Work center** | Năng lực, lịch làm việc, công thức tính thời gian, cost center, activity type và thông tin costing | Năng lực/thời gian của công đoạn và cơ sở phân bổ chi phí hoạt động |
| **Production version** | Liên kết BOM thay thế và routing/task list hợp lệ trong nhà máy, theo ngày và quy mô lô | Phiên bản hoặc nguồn lựa chọn để giải thích vì sao lệnh dùng bộ định mức nhất định |
| **Costing / Controlling** | Costing variant, quy tắc định giá vật tư, đơn giá activity, costing sheet, giá dịch vụ ngoài | **Planned costs** hoặc kết quả ước tính chi phí sơ bộ của lệnh, tùy cấu hình |
| **Order type / plant parameters** | Quy tắc chọn dữ liệu, lập lịch, số lệnh, quản lý trạng thái, xác nhận, quyết toán | Thuộc tính điều khiển và cách hệ thống xử lý lệnh |

### 2.1. Phân loại: chép vào lệnh hay tính lại?

| Hạng mục | Cơ chế nghiệp vụ thường gặp | Điều cần tránh kết luận nhầm |
|---|---|---|
| Danh sách component | **BOM explosion** tạo nhu cầu thành phần, có thể kèm quy tắc chọn, phân rã và quy đổi | Không phải mọi BOM item đều xuất hiện dưới đúng một dòng như trên BOM: có thể có phantom assembly, alternative item hoặc điều kiện chọn |
| Lượng yêu cầu của component | Tính từ lượng cơ sở BOM, số lượng lệnh, đơn vị đo, hao hụt và quy tắc làm tròn; một số mục có lượng cố định | Không mặc định lấy nguyên lượng trên BOM cho mọi cỡ lô |
| Công đoạn và work center | Chọn routing hợp lệ, chuyển các operation và giá trị liên quan vào lệnh | Routing đang có hiệu lực hôm nay có thể khác snapshot hoặc chỉnh sửa thủ công trong lệnh |
| Thời gian dự kiến | Từ standard values, công thức tại work center, số lượng lệnh và thông số lập lịch | Không phải lúc nào thời gian thiết lập cũng tỷ lệ với sản lượng |
| Chi phí vật liệu dự kiến | Lượng component dự kiến **nhân** giá xác định theo valuation strategy | BOM chỉ định lượng/cấu phần; không nhất thiết là nơi lưu đơn giá costing |
| Chi phí hoạt động dự kiến | Khối lượng activity từ operation/work center **nhân** activity price của cost center – activity type, theo kỳ/phiên bản thích hợp | Routing có thời gian nhưng thiếu công thức/đơn giá thì chi phí có thể không được tính đúng |
| Gia công ngoài, chi phí chung | Theo điều kiện mua hàng/định giá gia công ngoài và quy tắc overhead được cấu hình | Không cộng một tỷ lệ chi phí chung tùy ý nếu costing sheet không áp dụng |
| Chi phí thực tế | Hình thành từ các giao dịch cấp vật tư, xác nhận công đoạn, mua ngoài và phân bổ khác | Không xuất hiện chỉ vì đã sao chép BOM/routing lúc tạo lệnh |

**Chú ý về thuật ngữ:** trong một số tài liệu, “sao chép dữ liệu chi phí vào lệnh” được dùng như cách nói rút gọn. Về nghiệp vụ, cần tách **sao chép thông tin dùng để tính** và **tính toán/ghi nhận chi phí**. Hai bước có thời điểm, nguồn và rủi ro khác nhau.

## 3. Trình tự xác định dữ liệu khi tạo lệnh sản xuất

Lệnh có thể được tạo trực tiếp hoặc qua **chuyển đổi planned order từ MRP**. Mốc chọn dữ liệu nguồn, phương án thay thế và cách costing phụ thuộc phiên bản SAP, order type, plant và cấu hình. Một luồng kiểm chứng điển hình:

1. **Xác định header:** material thành phẩm, plant, order type, số lượng, ngày bắt đầu/kết thúc cơ bản, đơn vị đo, trạng thái và quan hệ với planned order nếu có.
2. **Chọn production version/BOM/task list:** kiểm tra phiên bản có hiệu lực tại thời điểm liên quan và nằm trong khoảng cỡ lô; kiểm tra BOM usage, alternative BOM, routing group/counter và trạng thái được phép sử dụng. Với các kịch bản SAP S/4HANA, production version có vai trò quan trọng trong xác định BOM và routing; mức độ bắt buộc/cho phép lựa chọn khác cần kiểm tra trên hệ thống thực tế.
3. **Phân rã BOM:** hệ thống lập danh sách component, lượng yêu cầu, đơn vị, ngày nhu cầu, nơi cấp hàng và reservation tương ứng; xử lý vật tư phantom hoặc các quy tắc đặc biệt nếu có.
4. **Chọn routing:** tạo các operation, work center, standard values, control key, quan hệ công đoạn; lập lịch theo công thức và cấu hình phù hợp.
5. **Ước tính chi phí sơ bộ:** căn cứ dữ liệu chi phí được phép tính, material valuation, activity rate, gia công ngoài, overhead; cách kích hoạt/tính lại planned costs có thể khác theo thiết lập.
6. **Lưu và tiếp tục vòng đời:** release, cấp vật tư, xác nhận, nhập kho thành phẩm, hoàn tất kỹ thuật, xử lý chi phí và settlement theo quy trình áp dụng.

**Những mốc cần ghi trong biên bản kiểm tra:** số lệnh, người tạo, thời điểm tạo/chuyển đổi, ngày BOM explosion hoặc ngày dùng để chọn dữ liệu, cỡ lô, production version, BOM alternative, task list, thời điểm chi phí kế hoạch được tính lại và trạng thái lệnh. **Không suy ra BOM explosion date chỉ từ ngày người dùng bấm tạo lệnh**; ngày được hệ thống sử dụng có thể khác tùy thiết lập.

### 3.1. Ví dụ các nơi kiểm chứng trong SAP GUI

| Giao dịch thường dùng | Mục đích đọc/đối chiếu |
|---|---|
| **MM03** | Xem material master: đơn vị, plant/MRP, thông tin kế toán định giá |
| **CS03** | Xem BOM và các thông tin như usage, alternative, base quantity, item quantity, validity |
| **CA03** | Xem routing: operation, work center, standard values và control key |
| **CR03** | Xem work center, dữ liệu năng lực và cấu hình costing liên quan |
| **C223** | Xem/quản lý production version nếu được triển khai và phân quyền |
| **MD04** | Kiểm tra nhu cầu/nguồn cung và planned order trước khi chuyển đổi |
| **CO03** | Xem header, component, operation, trạng thái và chi phí của production order |
| **CO02** | Thay đổi lệnh hoặc đọc lại dữ liệu chủ khi được phép; phải kiểm soát tác động và log |
| **COOIS** | Báo cáo/tổng hợp lệnh, component và operation theo phạm vi lọc |
| **CK13N** | Xem material cost estimate để tham khảo cấu trúc giá thành chuẩn; **không thay thế báo cáo planned cost riêng của production order** |

Tên tab, nhãn menu, ứng dụng Fiori tương đương và khả năng chỉnh sửa phụ thuộc phiên bản hệ thống/phân quyền. Những giao dịch trên là điểm bắt đầu tìm bằng chứng, không phải hướng dẫn thao tác bắt buộc cho mọi hệ thống.

## 4. Kiểm tra BOM được đưa vào lệnh

### 4.1. Kiểm tra đúng phiên bản và điều kiện chọn

Trước khi kiểm từng lượng component, xác nhận:

- **Đúng thành phẩm và plant:** hai BOM ở hai nhà máy có thể khác cấu phần hoặc lượng.
- **Đúng BOM usage/alternative:** một thành phẩm có thể có BOM sản xuất và phương án thay thế khác nhau.
- **Đúng hiệu lực:** ngày bắt đầu/kết thúc, change number hoặc điều kiện hiệu lực được hệ thống áp dụng phải phù hợp với **ngày phân rã BOM** của lệnh.
- **Đúng cỡ lô:** phương án được chọn phải thỏa khoảng lot-size đã cấu hình; cùng thành phẩm nhưng lô nhỏ và lô lớn có thể dùng công thức/công nghệ khác.
- **Đúng production version:** nếu lệnh tham chiếu production version, kiểm tra nó đang liên kết đến BOM/routing nào. Đừng chỉ nhìn BOM thay thế “mặc định” của material.
- **Đúng loại item:** vật tư kho, không quản lý tồn kho, phantom, item thay thế, thành phần đồng sản phẩm/phụ phẩm (nếu kịch bản có áp dụng) có thể có cách tạo nhu cầu/hạch toán khác nhau.

### 4.2. Đối chiếu lượng component

Với component thông thường, không hao hụt và cùng đơn vị, phép kiểm sơ bộ là:

\[
\text{Component requirement}
= \frac{\text{Order quantity}}{\text{BOM base quantity}}
\times \text{BOM component quantity}
\]

Sau đó phải xem có **component scrap**, **assembly scrap**, **operation scrap**, lượng cố định, chuyển đổi đơn vị, chia lô, làm tròn hoặc logic chọn đặc biệt không. Từng loại hao hụt có cách áp dụng riêng theo thiết lập; **không cộng cơ học mọi phần trăm hao hụt rồi nhân một lần**.

Một checklist ở cấp component gồm:

| Thuộc tính | Cần kiểm chứng | Ví dụ lỗi |
|---|---|---|
| Material/component | Mã và trạng thái hiệu lực đúng | BOM mới thay RM-02 bằng RM-02B nhưng lệnh đang sử dụng phiên bản cũ |
| Required quantity | Đúng lượng sau explosion, hao hụt và rounding | BOM theo 1 thành phẩm nhưng người kiểm quên nhân số lượng lệnh |
| UoM | Đơn vị BOM, đơn vị cơ sở, chuyển đổi chính xác | 200 kg bị đối chiếu trực tiếp với 200 g |
| Fixed quantity | Có/không đánh dấu lượng cố định | 10 lít chất vệ sinh cho cả mẻ bị nhân thành 1.000 lít |
| Requirement date | Phù hợp ngày cần ở công đoạn hoặc lịch cấp vật tư | Thành phần được yêu cầu sau thời điểm cần dùng |
| Storage location / issue | Kho nguồn, đặc tính backflush/bulk material theo chính sách | Tưởng không có 261 nên kết luận chưa dùng vật tư, dù hệ thống đang chờ xác nhận backflush |
| Reservation / status | Dòng tồn tại và không bị xóa/đóng ngoài ý muốn | Dòng master có trong BOM nhưng reservation đã bị xóa thủ công |

Trong hệ thống có **phantom assembly**, BOM cấp dưới có thể được phân rã thành các component trực tiếp của lệnh thay vì hiển thị một dòng nguyên vẹn của cụm trung gian. Nếu có **alternative item** hoặc lựa chọn theo điều kiện, cần so từng phương án được chọn với logic thực tế, không yêu cầu lệnh chứa mọi phương án cùng lúc.

## 5. Kiểm tra công đoạn và work center được đưa vào lệnh

Routing định nghĩa **làm gì và làm theo thứ tự nào**; work center là nơi gắn với **năng lực, lịch làm việc, công thức lập lịch và cơ sở chi phí**. Kiểm tra công đoạn phải bám theo routing/task list đã được **thực sự chọn** cho lệnh, cùng dữ liệu tại thời điểm chọn.

| Nội dung kiểm | Vấn đề cần trả lời |
|---|---|
| Operation number và sequence | Lệnh có đủ các công đoạn cần sản xuất? Có parallel/alternative sequence, rework hoặc thao tác bổ sung hợp lệ? |
| Work center và plant | Công đoạn được giao đúng máy/tổ làm việc/nhà máy? Work center có hiệu lực và được phép sử dụng? |
| Control key | Công đoạn có được lên lịch, yêu cầu xác nhận, tạo yêu cầu mua gia công ngoài và được tính chi phí theo cấu hình mong muốn? |
| Standard values | Setup time, machine time, labor time hoặc giá trị chuẩn khác đúng với routing và cỡ lô? |
| Formula và base quantity | Giá trị chuẩn được chuyển thành thời gian/năng lực/hoạt động qua công thức nào? Có chi phí cố định theo mẻ và chi phí biến đổi theo số lượng? |
| Cost center – activity type | Work center/công đoạn gắn đúng đối tượng nhận phí và loại hoạt động, còn hiệu lực ở kỳ lập kế hoạch? |
| External processing | Công đoạn thuê ngoài có control key, thông tin mua hàng và cơ sở giá phù hợp, hay đang bị tính như công đoạn nội bộ? |
| Xác nhận/tiến độ | Có xác nhận, yield/scrap, thời điểm bắt đầu/kết thúc khác với planning? Nếu khác, đã phát sinh thay đổi có chủ đích? |

Ví dụ routing quy định **1,5 giờ setup cho một lần chạy máy** và **0,2 giờ gia công trên một sản phẩm**. Với lệnh 100 sản phẩm, tổng thời gian dự kiến của hai hoạt động là 1,5 giờ setup và 20 giờ gia công; nếu tăng thành 120 sản phẩm thì setup vẫn 1,5 giờ còn gia công thành 24 giờ, **giả sử công thức và định mức không đổi**. Không được nhân cả setup time lên 120 lần.

**Cảnh báo về “sao chép”:** thay routing hoặc work center trong dữ liệu chủ sau lúc tạo lệnh thường **không tự động cập nhật các operation đã lưu**. Lệnh có thể còn một work center cũ, và điều này có thể đúng vì đơn hàng được lập theo phương án cũ hoặc đã được thay đổi thủ công có phê duyệt. Nếu thực sự cần cập nhật, kiểm tra chức năng đọc lại dữ liệu chủ của lệnh, quyền, trạng thái, hậu quả với component, lịch, confirmation và chi phí trước khi thực hiện.

## 6. Kiểm tra nguồn và phép tính chi phí kế hoạch

Đối với sản xuất rời rạc theo lệnh, có thể chia chi phí dự kiến thành các nhóm:

\[
\begin{aligned}
\text{Planned order cost} ={}&
\text{Planned material cost}\\
&+ \text{Planned internal activity cost}\\
&+ \text{Planned external processing cost}\\
&+ \text{Applicable planned overhead/other costs}
\end{aligned}
\]

Công thức trên nhằm giải thích thành phần, **không tự đặt ra việc mọi hệ thống đều có đủ các nhóm**. Kết quả thực tế chịu tác động của costing variant, valuation variant, cấu hình order type/plant, phương pháp định giá và thời điểm chạy/tính lại.

### 6.1. Vật liệu

Kiểm tra **số lượng component trong lệnh** trước, sau đó kiểm tra nguồn **đơn giá được hệ thống chọn**. Tùy phương pháp định giá/cấu hình, giá có thể dựa trên giá chuẩn, giá bình quân, giá từ kế hoạch hoặc chiến lược định giá thích hợp. BOM thường không phải nơi lưu đơn giá.

Đối với nguyên vật liệu từ MM, cần đối chiếu material master và dữ liệu định giá tương ứng với **plant/valuation area, currency và thời điểm đánh giá**. Nếu đơn giá trong material master đã đổi, không thể mặc nhiên suy ra chi phí kế hoạch cũ của production order phải đổi theo.

### 6.2. Hoạt động nội bộ

Chi phí hoạt động thường được hình thành theo logic:

\[
\text{Planned activity cost}
= \text{Planned activity quantity}
\times \text{Activity price}
\]

Trong đó:

- **Planned activity quantity** đến từ công đoạn, standard values và công thức của work center, có thể chịu ảnh hưởng bởi số lượng lệnh và đơn vị.
- **Activity price** gắn với cost center, activity type và kỳ/phiên bản kế hoạch liên quan trong CO; có thể tham khảo công cụ lập kế hoạch giá hoạt động như **KP26** ở môi trường sử dụng cơ chế tương ứng.
- **Cost relevance** của công đoạn, định nghĩa công thức, mã hoạt động và thời hạn hiệu lực phải phù hợp. Công đoạn có thời gian chuẩn nhưng thiếu nguồn giá hoạt động thì có thể không tạo được mức chi phí như kỳ vọng.

### 6.3. Gia công ngoài và chi phí chung

**External processing** cần đối chiếu cả operation có nghiệp vụ mua ngoài, giá dự kiến theo logic mua hàng được cấu hình và chứng từ mua/tiếp nhận dịch vụ liên quan khi phát sinh. Không cộng thêm chi phí nhân công nội bộ cho cùng một công đoạn nếu không có cơ sở.

**Overhead** có thể được tính theo *costing sheet* hoặc quy tắc phân bổ được thiết lập: ví dụ một tỷ lệ theo chi phí vật liệu trực tiếp. Cần kiểm tra **base**, tỷ lệ, ngày hiệu lực, điều kiện áp dụng và nhóm chi phí. Nếu doanh nghiệp chưa cấu hình overhead cho lệnh, không tự thêm tỷ lệ minh họa vào báo cáo thực tế.

### 6.4. Bốn con số dễ bị nhầm

| Khái niệm | Ý nghĩa | Nguồn/điểm nhìn |
|---|---|---|
| **Standard cost / standard price** | Giá tham chiếu để định giá thành phẩm/nguyên vật liệu theo chính sách kế toán | Material valuation và material cost estimate thích hợp; ví dụ xem CK13N |
| **Planned order cost** | Chi phí dự kiến cho **lệnh cụ thể** với số lượng, BOM, routing, giá và các lựa chọn lúc tính | Cost analysis hoặc kết quả ước tính sơ bộ của chính lệnh |
| **Actual order cost** | Chi phí thực tế phát sinh qua goods issue, activity allocation, mua ngoài và phân bổ khác | Chứng từ MM, confirmation, FI/CO và báo cáo chi phí lệnh |
| **Variance / WIP / settlement** | Chênh lệch, sản phẩm dở dang và xử lý cuối kỳ theo quy tắc controlling | Quy trình Product Cost by Order, trạng thái lệnh và cấu hình kỳ kế toán |

**Tại thời điểm tạo lệnh**, planned cost là số dùng để chuẩn bị và kiểm soát; **khi xuất vật tư và xác nhận công đoạn**, actual cost bắt đầu phát sinh. Không coi planned cost là một bút toán FI đã ghi nhận. Cũng không lấy một giá thành chuẩn trên CK13N rồi mặc định đó là chi phí toàn bộ của production order có kích cỡ lô bất kỳ.

## 7. Tình huống kiểm chứng trọn vẹn: lệnh 100 thành phẩm

### 7.1. Dữ liệu giả định

Nhà máy **1000** tạo lệnh sản xuất minh họa **100000123** cho **FG-100**, số lượng **100 cái (EA)**. Lệnh chọn **production version 0001**, **BOM alternative 01** và routing **nhóm RT-100, group counter 01**. Giả sử mọi nguồn đều có hiệu lực ở ngày selection, không có thành phần thay thế, không phát sinh hao hụt, không có chuyển đổi đơn vị ngoài bảng, và chi phí tính bằng **VND**.

BOM có **base quantity 1 EA thành phẩm**, gồm:

| Component | Loại và quy tắc lượng | Định mức ở BOM | Lượng yêu cầu trong lệnh 100 EA | Đơn giá kế hoạch giả định | Thành tiền |
|---|---|---:|---:|---:|---:|
| RM-01: thép | Biến đổi theo sản lượng | 2 kg/EA | 200 kg | 30.000 VND/kg | 6.000.000 VND |
| RM-02: bộ chi tiết | Biến đổi theo sản lượng | 1 bộ/EA | 100 bộ | 25.000 VND/bộ | 2.500.000 VND |
| RM-03: chất vệ sinh thiết bị | **Fixed quantity** cho mẻ | 10 lít/mẻ | 10 lít | 40.000 VND/lít | 400.000 VND |
| **Tổng vật liệu** | | | | | **8.900.000 VND** |

Với RM-03, cờ **fixed quantity** là điều kiện quan trọng: nếu bỏ cờ và hệ thống coi 10 lít là lượng biến đổi trên mỗi base quantity 1 EA, nhu cầu tính cho 100 EA sẽ bị phóng đại. Trong tình huống thực tế, người kiểm tra cần xem quy tắc định mức và cách tạo reservation của chính lệnh.

Routing có ba công đoạn:

| Operation | Work center giả định | Activity | Công thức thời gian cho lô 100 EA | Giá hoạt động kế hoạch | Chi phí |
|---|---|---|---|---:|---:|
| 0010: Chuẩn bị máy | WC-SET | Setup | 1,5 giờ cố định/mẻ | 400.000 VND/giờ | 600.000 VND |
| 0020: Gia công | WC-MCH | Machine | 0,2 giờ/EA × 100 = 20 giờ | 300.000 VND/giờ | 6.000.000 VND |
| 0030: Hoàn thiện | WC-FIN | Labor | 0,1 giờ/EA × 100 = 10 giờ | 200.000 VND/giờ | 2.000.000 VND |
| **Tổng hoạt động nội bộ** | | | | | **8.600.000 VND** |

Giả sử thêm **overhead kế hoạch 5% trên chi phí vật liệu trực tiếp**, đúng theo một costing sheet đã được xác định cho ví dụ. Không có gia công ngoài và chi phí khác.

### 7.2. Tính và kiểm chứng chi phí

| Thành phần | Phép tính | Tổng |
|---|---|---:|
| Vật liệu | 6.000.000 + 2.500.000 + 400.000 | **8.900.000 VND** |
| Activity | 600.000 + 6.000.000 + 2.000.000 | **8.600.000 VND** |
| Overhead | 8.900.000 × 5% | **445.000 VND** |
| **Planned order cost** | 8.900.000 + 8.600.000 + 445.000 | **17.945.000 VND** |
| **Planned cost/EA** | 17.945.000 ÷ 100 EA | **179.450 VND/EA** |

Muốn xác nhận số **17.945.000 VND** trên SAP, người kiểm tra phải truy đến được các nguồn: ba dòng component với lượng/đơn giá; ba operation với hoạt động, giờ và giá hoạt động; base/tỷ lệ overhead; đơn vị, tiền tệ và kỳ định giá. Một số tổng có thể khác ví dụ do làm tròn, chi phí khác hoặc thiết lập actual của doanh nghiệp.

### 7.3. Đối chiếu ba chiều cùng lúc

**Chiều BOM → lệnh:** kiểm tra đúng 200 kg RM-01, 100 bộ RM-02, 10 lít RM-03 và việc RM-03 có cờ fixed quantity. Có hay không reservation được tạo đúng; không được kết luận chỉ dựa vào tổng 8,9 triệu VND.

**Chiều routing/work center → lệnh:** đúng ba operation 0010–0030; xác nhận work center và công thức; setup 1,5 giờ không tỷ lệ theo sản lượng, machine 20 giờ, labor 10 giờ.

**Chiều CO → planned cost:** giờ hoạt động được định giá bằng đúng activity rate của cost center–activity type; nguyên vật liệu dùng valuation price phù hợp; overhead áp đúng base. Nếu thiếu activity price cho 0020, tổng planned cost sẽ không còn khớp; cần phân tích dữ liệu CO và costing trước khi sửa routing.

## 8. Khi dữ liệu chủ thay đổi sau khi lệnh đã tồn tại

Giả sử sau ngày tạo lệnh 100000123, kỹ thuật sửa BOM để mức dùng RM-02 tăng từ **1 bộ/EA** lên **1,1 bộ/EA**, áp dụng cho một ngày hiệu lực mới. Người dùng mở **CS03** với ngày mới sẽ thấy định mức tương ứng là 1,1; nhưng **CO03** có thể vẫn hiển thị **100 bộ** từ BOM đã được chọn trước đó.

Sự khác biệt này **chưa đủ để kết luận lệnh sai**. Phải lần theo:

1. Ngày lựa chọn BOM của lệnh và hiệu lực thay đổi theo Engineering Change Management nếu có.
2. Production version, BOM usage/alternative và phạm vi plant/lot size đã dùng.
3. Những lần **read PP master data**, explosion lại, chỉnh sửa thủ công hoặc thay thế component sau khi tạo lệnh.
4. Tình trạng lệnh đã phát hành, có reservation, hàng đã xuất, công đoạn đã xác nhận hoặc chi phí đã phát sinh hay chưa.
5. Quyết định nghiệp vụ: tiếp tục theo phương án cũ, cập nhật **các phần chưa thực hiện** theo phương án mới, hoặc tạo biện pháp kiểm soát khác theo quy trình phê duyệt.

Tương tự, nếu routing gốc đổi 0020 từ 0,2 lên 0,25 giờ/EA, lệnh cũ có thể còn 20 giờ thay vì 25 giờ. Cần kiểm tra bằng chứng thay đổi và **phiên bản/thời điểm tạo operation của lệnh**. Việc yêu cầu lệnh luôn trùng master “mới nhất” sẽ gây sai số đối với các lệnh có hiệu lực trước thay đổi.

**Nguyên tắc kiểm soát:** không đọc lại dữ liệu chủ hàng loạt khi chưa đánh giá reservation, goods issue, xác nhận, lịch và chi phí. Nếu đã phát sinh chứng từ, phải xác định cách sửa sai và reversal cần thiết theo nghiệp vụ. Thay số trên header không tự động đảo ngược các bút toán MM/FI/CO đã được ghi nhận.

## 9. Từ chi phí kế hoạch đến thực tế sản xuất

Sau khi lệnh được release theo quy trình, dữ liệu từ lệnh hướng dẫn việc cấp phát và xác nhận. Những dòng chứng từ sau có thể xuất hiện, tùy cấu hình và cách làm tại nhà máy:

| Hoạt động | Ví dụ giao dịch/movement | Ảnh hưởng kiểm chứng |
|---|---|---|
| Cấp vật tư cho sản xuất | **Movement 261**, hoặc backflush khi xác nhận; movement **262** khi đảo phù hợp | So sánh lượng đã cấp với required quantity của component; kiểm tra material document và giá trị ghi nhận |
| Xác nhận công đoạn | Ví dụ **CO11N** hoặc **CO15** tùy kịch bản | So yield, scrap, giờ máy/nhân công và actual activity cost với standard values |
| Gia công ngoài | Chứng từ mua hàng, nhận hàng/dịch vụ và phát sinh CO phù hợp | Đối chiếu operation thuê ngoài, đơn giá, lượng và chứng từ mua |
| Nhập kho thành phẩm | Thông thường **movement 101**; **102** để đảo khi phù hợp | Xác nhận lượng nhập, giá trị nhập kho và quan hệ với lệnh; không đồng nhất với mọi chi phí thực tế của lệnh |
| Hoàn tất và khóa kỳ | Trạng thái như **TECO**, báo cáo WIP/variance, settlement tùy cấu hình | Xác định giá trị dở dang, chênh lệch và xử lý cuối kỳ; kiểm tra kỳ kế toán |

Trong hệ thống S/4HANA hoặc ECC, cách các hoạt động tạo dòng FI/CO, phạm vi cost component và logic settlement phụ thuộc phương pháp costing, kế toán tồn kho và cấu hình nhà máy. **Không giả định một confirmation luôn tạo ra cùng loại bút toán FI** hoặc movement 101 bằng chi phí thực tế đã chi.

### Ví dụ phát sinh sai lệch lượng và giờ

Giữ nguyên lệnh 100 EA ở mục 7. Đến cuối mẻ, giả sử:

- RM-01 đã cấp thực tế **210 kg**, cao hơn planned 200 kg, cùng đơn giá giả định 30.000 VND/kg → phần chi phí vật liệu trực tiếp tăng **300.000 VND**.
- Operation 0020 xác nhận thực tế **22 giờ máy**, cao hơn planned 20 giờ, giá hoạt động giả định không đổi 300.000 VND/giờ → phần chi phí hoạt động tăng **600.000 VND**.
- Các thành phần khác giữ đúng kế hoạch và chưa xét thay đổi phân bổ overhead, tỷ giá, đơn giá thực tế, WIP hoặc settlement.

**Tổng tăng chi phí trực tiếp đang xét: 900.000 VND.** Đây là phép đối chiếu **một phần** giữa định mức và thực tế; chưa phải kết luận variance kế toán cuối kỳ. Nếu phát sinh hoàn trả RM-01 bằng movement 262, số lượng ròng phải được tính lại theo chứng từ.

Đường truy nguyên hữu ích: **lệnh → planned component/operation → vật tư đã xuất & xác nhận → dòng chi phí CO → chứng từ nguồn và kỳ hạch toán**. Không sử dụng chỉ mỗi cost total để quyết định thiếu vật tư hay kém năng suất.

## 10. Quy trình kiểm chứng trên hệ thống: từ lệnh đến nguyên nhân sai lệch

### Bước 1 — Khóa ngữ cảnh kiểm tra

Ghi lại ít nhất **order number, order type, material, plant, quantity, UoM, basic dates, BOM explosion date, production version, BOM alternative, routing group/counter và order status**. Xác định bài toán là kiểm tra **tại lúc tạo lệnh**, **trước khi release**, hay **đối chiếu sau khi đã sản xuất**.

Nếu là đối chiếu lệnh cũ với dữ liệu chủ hiện tại, cần truy ngược thời điểm hiệu lực và log chỉnh sửa thay vì lấy master hôm nay làm chuẩn duy nhất.

### Bước 2 — Đối chiếu component

1. Từ CO03 lấy danh sách component và required quantity của lệnh, cùng reservation/status liên quan.
2. Dùng CS03 với **plant, ngày hiệu lực, usage, alternative** phù hợp; kiểm tra các lựa chọn từ production version nếu có.
3. Tái lập quantity explosion có xét base quantity, fixed quantity, scrap, UoM và item selection.
4. Với mọi chênh lệch, ghi rõ thuộc nhóm: **chọn sai BOM**, **công thức lượng**, **đổi đơn vị**, **thay đổi master sau snapshot** hay **chỉnh sửa lệnh**.
5. Khi đã phát sinh xuất vật tư, bổ sung lượng issue/return thực tế, tránh gộp **planned requirement** và **actual consumption**.

### Bước 3 — Đối chiếu operation

1. Từ CO03 lấy operation, work center, control key, standard values, schedule.
2. Dùng CA03/CR03 kiểm routing đã được chọn và dữ liệu work center hợp lệ tại thời điểm liên quan.
3. Tính lại thời gian theo công thức cho đúng cỡ lô; kiểm chứng fixed setup, machine/labor quantity và các hoạt động tính chi phí.
4. Xác định thay đổi có chủ ý khi operation trong lệnh không giống routing hiện tại; nếu có external processing, đối soát với luồng mua ngoài.

### Bước 4 — Đối chiếu planned cost

1. Xem báo cáo chi phí của **chính production order**, xác nhận đã tính chi phí kế hoạch đúng thời điểm và cấu hình.
2. Kiểm giá nguyên vật liệu theo valuation strategy và ngày/kỳ; không lấy BOM làm nguồn giá mặc định.
3. Kiểm work center → cost center/activity type → formula/quantity → activity rate ở CO, đúng kỳ và đơn vị.
4. Kiểm costing variant, cost relevance, external processing, overhead base và tỷ lệ được cấu hình.
5. So tổng cost component với tổng planned cost; nếu khác phải chỉ ra từng dòng làm phát sinh sai khác, gồm làm tròn hoặc chi phí không nằm trong ví dụ.

### Bước 5 — Đối chiếu thực tế và kết luận

Đối với lệnh đã hoạt động, kiểm tra vật tư 261/262, xác nhận, mua ngoài, nhập kho 101/102 và dòng chi phí FI/CO. Ghi nhận tình trạng **chứng từ đã hạch toán hay chưa**, sau đó phân loại sai lệch thành **master data**, **chọn dữ liệu lúc tạo lệnh**, **thay đổi lệnh**, **thao tác thực tế**, **định giá**, **phân bổ chi phí** hoặc **khác kỳ kế toán**.

Mẫu biên bản ngắn nên có các cột:

| Trường | Ví dụ |
|---|---|
| Khóa đối chiếu | Order 100000123, plant 1000, FG-100, 100 EA |
| Hạng mục | RM-02 required quantity |
| Dữ liệu lệnh | 100 bộ |
| Dữ liệu chủ tham chiếu | BOM mới 110 bộ cho 100 EA, hiệu lực sau ngày tạo lệnh |
| Nguồn và mốc | CO03; CS03; ngày BOM explosion; change record nếu có |
| Nguyên nhân sơ bộ | Master thay đổi sau snapshot; chưa thể kết luận lỗi lệnh |
| Tác động | Khả năng cấp vật tư/thiếu hụt và thay đổi planned cost |
| Đề xuất và phê duyệt | Trưởng sản xuất/Kỹ thuật xác nhận áp dụng định mức cũ hay mới; điều chỉnh theo quy trình |

## 11. Checklist nghiệm thu cho người làm SAP Functional

| Nhóm | Điều kiện PASS | Khi FAIL cần kiểm trước |
|---|---|---|
| Header | Material, plant, order type, quantity, UoM và ngày chọn nguồn nhất quán | Đơn vị, nhầm nhà máy, nhầm lệnh hoặc ngày hiệu lực |
| Production version/BOM | Đúng production version, usage, alternative, lot size, trạng thái và hiệu lực | Quy tắc selection, BOM bị thay đổi theo change number |
| Component | Đúng mã, lượng đã explosion, scrap/fixed quantity, ngày và kho dự kiến | Base quantity, UoM, phantom/alternative, reservation bị sửa |
| Routing | Đúng operation, sequence, work center, control key, standard values | Nhầm group/counter, thay master sau khi tạo lệnh, thao tác sửa thủ công |
| Activity | Thời gian/quantity đúng công thức và giá từ CO hợp lệ | Work center formula, cost center, activity type, giá thiếu/hết hiệu lực |
| Planned cost | Chi phí theo component, activity và overhead cộng về đúng tổng | Valuation variant, costing relevance, rounding, giá khác kỳ |
| Actual | Có căn cứ chứng từ để giải thích xuất vật tư và giờ xác nhận | Lượng cấp/hoàn trả, lỗi backflush, xác nhận trùng hoặc sai sản lượng |
| FI/CO | Phân biệt planned, actual, WIP, variance và settlement theo kỳ | Chênh lệch ngày chứng từ/kỳ ghi sổ, giá/đối tượng hạch toán |
| Thay đổi | Có lịch sử, người phê duyệt và tác động của việc đọc lại master | So nhầm master hiện tại với snapshot hoặc sửa lệnh đã có posting |

### Các lỗi thường gặp và hướng chẩn đoán

**Lệnh thiếu một component so với BOM:** kiểm production version, BOM item selection, hiệu lực, phantom, trạng thái dòng và thay đổi thủ công trước khi thêm vật tư vào lệnh.

**Required quantity bị nhân quá lớn:** kiểm BOM base quantity, UoM conversion, cờ fixed quantity, scrap và cách làm tròn.

**Công đoạn có đúng giờ nhưng planned activity cost bằng 0:** kiểm costing relevance, work center costing formula, cost center/activity type và activity price cho kỳ tương ứng.

**Giá thành kế hoạch khác giá chuẩn trên vật tư:** kiểm mục đích hai giá, kích cỡ lô, định mức hiện hành, costing/valuation strategy và thời điểm chụp kết quả; đây không tự động là lỗi.

**Chi phí thực tế cao hơn dù vật tư đủ:** kiểm số giờ xác nhận, đơn giá hoạt động, service procurement, backflush, overhead và chứng từ được đảo hoặc ghi vào sai kỳ.

**CO03 khác CS03 hoặc CA03:** kiểm ngày selection, production version, phương án BOM/routing và lịch sử đọc lại dữ liệu chủ trước khi đề xuất sửa.

## 12. Bài tập tự kiểm tra

Giữ nguyên giả định ở mục 7, nhưng lập **một lệnh mới 120 EA** cùng FG-100, plant, BOM alternative, routing, giá và costing sheet. Các dữ liệu chủ, ngày hiệu lực và định mức giữ nguyên; **RM-03 vẫn là 10 lít cố định cho mỗi mẻ**. Không có hao hụt và gia công ngoài.

Yêu cầu:

1. Tính required quantity của RM-01, RM-02, RM-03.
2. Tính planned hours của operation 0010, 0020 và 0030.
3. Tính lại planned material cost, activity cost, overhead (5% vật liệu) và tổng planned order cost.
4. So sánh đơn giá kế hoạch trên 1 EA với lệnh 100 EA. Giải thích tại sao chi phí mỗi EA có thể giảm dù tổng chi phí tăng.
5. Nếu lệnh 120 EA lại có operation 0020 với 25 giờ thay vì 24 giờ, cần kiểm những nguồn nào trước khi xác định đó là lỗi?

<details>
<summary>Đáp án tự đối chiếu</summary>

**1. Lượng vật tư:** RM-01 = 120 × 2 = **240 kg**; RM-02 = 120 × 1 = **120 bộ**; RM-03 = **10 lít** do fixed quantity.

**2. Giờ hoạt động:** 0010 = **1,5 giờ setup**; 0020 = 120 × 0,2 = **24 giờ machine**; 0030 = 120 × 0,1 = **12 giờ labor**.

**3. Chi phí:**

| Hạng mục | Phép tính | Thành tiền |
|---|---|---:|
| Vật liệu | 240 × 30.000 + 120 × 25.000 + 10 × 40.000 | **10.600.000 VND** |
| Activity | 1,5 × 400.000 + 24 × 300.000 + 12 × 200.000 | **10.200.000 VND** |
| Overhead | 10.600.000 × 5% | **530.000 VND** |
| **Tổng planned cost** | 10.600.000 + 10.200.000 + 530.000 | **21.330.000 VND** |
| **Đơn giá kế hoạch** | 21.330.000 ÷ 120 | **177.750 VND/EA** |

**4. So sánh:** lệnh 100 EA có **179.450 VND/EA**; lệnh 120 EA có **177.750 VND/EA**, giảm **1.700 VND/EA**, do chi phí setup 1,5 giờ và RM-03 10 lít được phân bổ trên nhiều sản phẩm hơn. Tổng chi phí tăng từ 17.945.000 lên 21.330.000 VND vì lượng biến đổi tăng.

**5. Sai lệch giờ:** xem công thức và standard values của routing, work center, task list thực tế được chọn, thời điểm hiệu lực, số lượng lệnh dùng để tính, thay đổi thủ công/đọc lại master và các tham số lập lịch. Không tự sửa từ 25 xuống 24 chỉ theo số của routing hiện tại.

</details>

## 13. Kết luận nghiệp vụ và nguồn tra cứu

Muốn xác minh production order, phải đối chiếu đúng **bộ dữ liệu chủ được chọn**, **dữ liệu đã lưu trên lệnh**, **quy tắc tính lượng và thời gian**, rồi mới đến **các nguồn định giá CO**. Với lệnh đã sản xuất, bổ sung luồng **chứng từ vật tư – xác nhận công đoạn – chi phí thực tế – xử lý cuối kỳ**. Việc BOM/routing hiện tại khác lệnh chưa đủ để xác định sai; chứng cứ về ngày hiệu lực, phiên bản và lịch sử thao tác là bắt buộc.

Các chủ đề tham khảo trên **SAP Help Portal** theo phiên bản hệ thống đang sử dụng: *Production Orders in Discrete Manufacturing*, *Bill of Material Explosion*, *Routings and Work Centers*, *Production Versions*, *Preliminary Costing of Production Orders*, *Product Cost by Order*, *Goods Movements for Production Orders* và *Production Order Confirmations*. Trước khi áp dụng vào dự án, xác minh các chức năng và tên trường trên hệ thống SAP ECC/SAP S/4HANA thực tế, bởi phạm vi dữ liệu chủ, cơ chế giá và ứng dụng giao diện có thể khác theo release/cấu hình.
