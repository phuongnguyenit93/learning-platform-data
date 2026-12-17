# Cấu hình và kiểm chứng chu trình bán hàng từ đơn bán đến thu tiền

## 1. Kết quả cần đạt và ranh giới bài thực hành

Một chu trình Order-to-Cash không hoàn tất chỉ vì đơn bán hiển thị đã giao đủ. Người cấu hình SAP Functional cần nối được ba tuyến bằng chứng:

1. **Tuyến số lượng:** đơn bán → outbound delivery → xác nhận kho → xuất hàng → nhận lại hàng trả.
2. **Tuyến giá trị:** giá trên đơn → hóa đơn → chứng từ giảm → doanh thu và giá vốn.
3. **Tuyến thanh toán:** khoản phải thu → tiền khách trả → các khoản còn mở và tham chiếu bù trừ.

Bài thực hành dùng ca **TM-08**, công ty **TM01**, kho **K01**, hàng **HH-08**, khách **KH-08**, tháng 06/2026 theo giờ Việt Nam. Các mã này là định danh nghiệp vụ giả lập, không phải mã cấu hình SAP chuẩn.

Mục tiêu là thiết lập một đường đi kiểm thử được: bán chịu 75 chiếc, giao thành hai lần, lập một hóa đơn, nhận lại 5 chiếc, ghi giảm công nợ và nhận một phần tiền. Người học phải xác định cấu hình nào cho phép đường đi ấy và chứng minh kết quả ở từng giao điểm SD–kho–FI-AR.

**Phạm vi:**

- Dùng VND, đơn vị chiếc; thuế, chiết khấu, chênh lệch tỷ giá trong ca chính đều bằng 0.
- Hàng trả đủ điều kiện bán, nhưng vẫn cần bước xác nhận và giải phóng tồn theo quy trình thử.
- Tồn, phải thu và phải trả đầu ca chính bằng 0. Hàng bán được cung cấp bởi hai lần nhập đã nêu trong đề.
- Chỉ thao tác trên môi trường đào tạo đã được cấp quyền. Không gửi hóa đơn thật, không kết nối ngân hàng thật, không phát lệnh giao vận thực tế.
- Bài viết mô tả thiết kế và cách kiểm chứng, không khẳng định đã chạy hệ thống SAP.
- Tên app, loại chứng từ, cơ chế cấu hình và vai trò cụ thể phải đối chiếu edition/release của hệ thống học tập. Không nhập một mã giao dịch chỉ vì thấy nó trên tài liệu của một edition khác.

SAP mô tả chuỗi tài liệu bán hàng từ đơn đến delivery, billing và kế toán; document flow giúp nối các chứng từ nhưng không thay thế việc kiểm tra dữ liệu từng bước. Xem [Sales Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/aa64b65334e6b54ce10000000a174cb4.html).

## 2. Đề bài TM-08: dữ kiện cần dùng

### 2.1. Nguồn hàng và điều kiện bán

PO-08 đặt 100 chiếc HH-08, giá mua 100.000 đồng/chiếc:

| Ngày | Sự kiện đã được phê duyệt | Lượng và nơi chứa |
|---|---|---|
| 04/06 | GR-81 nhận đợt một | 60 chiếc lô L8, HU-81, vị trí A01 |
| 07/06 | GR-82 nhận nốt đợt hai | 40 chiếc cùng lô L8, HU-82, vị trí A02 |
| 09/06 | SO-08 bán chịu cho KH-08 | 75 chiếc, giá 160.000 đồng/chiếc |

Trước SO-08, hạn mức **còn có thể sử dụng** là 13.000.000 đồng. Đây là số còn khả dụng trong ca chính, không tự đổi thành một khoản nợ cũ.

NCC-08 từng bị đình chỉ mua mới, nhưng việc nhận nốt PO-08 đã được phê duyệt. Bài này không cấu hình lại quy trình mua, không mở thêm đơn mua và không dùng khóa nhà cung cấp làm khóa bán hàng của KH-08.

### 2.2. Giao, lập hóa đơn, trả hàng và thu tiền

| Mốc | Mã nghiệp vụ | Dữ kiện bắt buộc |
|---|---|---|
| 10/06 | DL-81 | Giao 50 chiếc từ A01 |
| 11/06 | DL-82 | Giao 25 chiếc từ A02 |
| 12/06, 07:30 | Tin xuất DL-82 đến ERP | Phản ánh lần xuất thực ngày 11/06, không phải lần xuất mới |
| 12/06, 08:00 | AR-08 | Một hóa đơn cho cả hai delivery, tổng tiền hàng 12.000.000 đồng |
| 12/06, 10:00 | RT-08, CM-08 | Nhận lại 5 chiếc từ DL-82, nhập HU-RT08 tại A02, giảm phải thu 800.000 đồng |
| 15/06 | IN-08 | Cước mua 1.000.000 đồng phân bổ cho toàn bộ 100 chiếc |
| 20/06 | RC-08 | Thu khách 8.000.000 đồng, tham chiếu AR-08 |

Hai sự kiện lặp cần kiểm tra:

- Máy quét gửi lại tác vụ lấy 25 chiếc của DL-82.
- Yêu cầu RT-08 gửi lại **giữ nguyên mã**.

Không được tạo thêm lượng xuất, lượng nhập trả hoặc chứng từ giảm từ các lần gửi lặp này.

### 2.3. Sản phẩm bàn giao của người học

Trước khi xem phần tự đối chiếu, hãy chuẩn bị:

1. Bản ánh xạ các mã nghiệp vụ sang số chứng từ hệ thống thực tế.
2. Ma trận cấu hình và quyền xử lý.
3. Ảnh hoặc bản xuất document flow, trạng thái giao/billing/kế toán.
4. Bảng theo dõi số lượng theo lô, vị trí và HU.
5. Bảng phải thu KH-08 có các tham chiếu AR-08, CM-08, RC-08.
6. Bằng chứng hai sự kiện gửi lặp không tạo giao dịch thứ hai.
7. Danh sách sai lệch, người chịu trách nhiệm và điều kiện cho phép chạy lại.

Không điền số chứng từ SAP giả vào cột “đã tạo”. Nếu chỉ đọc tài liệu hoặc dựng bảng kỳ vọng, đánh dấu rõ **chưa chạy trên hệ thống**.

## 3. Chuẩn bị mô hình tổ chức và dữ liệu chủ

### 3.1. Không đồng nhất mã kho với mã cấu hình

Lập bảng ánh xạ trước khi cấu hình:

| Khái niệm bài tập | Cần xác nhận trong hệ thống thử | Sai lầm cần tránh |
|---|---|---|
| TM01 | Company code và các đơn vị bán được gán hợp lệ | Tự coi TM01 đồng thời là sales organization |
| K01 | Plant, storage location và warehouse number tương ứng | Coi một mã kho kinh doanh là mọi cấp tổ chức |
| A01, A02 | Vị trí kho theo mô hình đang dùng, ví dụ storage bin | Mặc định đây là FI account hoặc storage location |
| HU-81, HU-82, HU-RT08 | Handling unit và tham chiếu lô L8 | Gộp các kiện chỉ vì cùng lô |
| KH-08 | Business Partner với dữ liệu khách hàng cần thiết | Chỉ tạo tên khách nhưng thiếu dữ liệu bán hoặc kế toán |
| HH-08 | Product/material với view bán, giao, định giá cần thiết | Nhầm chiếc với kiện hoặc kg |

Nếu dùng EWM, xác nhận đường đi giữa delivery của ERP và đối tượng kho, trạng thái xử lý, mapping đơn vị và cơ chế trả kết quả. Nếu chỉ có kho đơn giản, vẫn phải giữ dấu vết phân tách vị trí/kiện bằng các khả năng mà môi trường hỗ trợ; không báo đã kiểm thử EWM khi chưa có EWM.

SAP xác định sales area theo sales organization, distribution channel và division; dữ liệu khách hàng, sản phẩm góp phần đề xuất đối tác, thanh toán, giao hàng và giá trên chứng từ. Xem [Data from Master Records](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b964b65334e6b54ce10000000a174cb4.html).

### 3.2. Kiểm tra dữ liệu KH-08

Ít nhất cần xác nhận:

- Sold-to, ship-to, bill-to, payer đúng vai trò; khác vai trò không có nghĩa phải là bốn BP khác nhau.
- Dữ liệu company code và tài khoản đối chiếu phải thu phù hợp mô hình FI.
- Điều khoản thanh toán có thật trong cấu hình thử; đề không cho ngày đến hạn cụ thể, không tự kết luận khoản 3.200.000 đồng đã quá hạn.
- VND, địa chỉ giao, điều kiện giao và dữ liệu xác định giá phù hợp.
- Quyền xem hạn mức khác quyền phê duyệt gỡ chặn tín dụng.
- Không có khóa bán, khóa giao hay khóa billing ngoài chủ đích kiểm thử.

### 3.3. Kiểm tra dữ liệu HH-08

Ghi đơn vị cơ sở và đơn vị bán đều là chiếc trong ca chính; nếu hệ thống có chuyển đổi thì phải chứng minh hệ số.

Kiểm tra bán từ plant nào, cấp khả dụng nào được xét và phần tồn nào được phép xuất. Tồn vật lý không tự động đồng nghĩa tồn được phép hứa giao. Hàng chờ kiểm hoặc kiện hàng trả chưa giải phóng phải được phân biệt với tồn khả dụng.

Giá mua ban đầu 100.000 đồng dùng để kiểm soát giá trị bài tập; không tự đặt lại giá chuẩn của material để ép kết quả. Ghi phương pháp định giá và cách xử lý cước mua mà hệ thống thử đã chọn.

## 4. Thiết kế cấu hình: mỗi quyết định có một phép thử

Không cần tạo mọi loại chứng từ mới. Ưu tiên bản sao cấu hình đào tạo được phê duyệt; tránh sửa trực tiếp đối tượng chuẩn dùng chung. Ghi giá trị trước/sau, lý do và khả năng hoàn nguyên.

| Nhóm | Quyết định cần ghi | Phép thử chứng minh |
|---|---|---|
| Đơn bán và item | Hàng lưu kho, có giao, có billing phù hợp | 75 chiếc sinh nhu cầu giao đúng, không lập FI-AR ngay khi lưu đơn |
| Schedule line | Có kiểm tra khả dụng và đi tiếp sang giao hàng | Có lịch giao hợp lệ, không xác nhận vượt tồn được phép |
| Giao từng phần | Cho phép hai lần 50 và 25 | Đợt một không đóng mất 25 chiếc còn lại |
| Xác định giá | Giá HH-08 cho KH-08 là 160.000 VND/chiếc | Kiểm tra điều kiện, đơn vị giá và tổng tiền |
| Giao và kho | Đúng điểm xuất, vị trí, lô, HU | DL-81 lấy A01; DL-82 lấy A02; không xuất thừa |
| Copy control/billing | Theo delivery và gom được hai nguồn hợp lệ | AR-08 có 75 chiếc, truy được 50/25 từ hai delivery |
| Hạch toán billing | Doanh thu và tài khoản đối chiếu khách đúng | Billing được chuyển FI, có journal entry cân bằng |
| Hàng trả | Có tham chiếu gốc, lượng trả và kiểm soát giảm tiền | 5 chiếc chỉ tạo một lần nhận lại và một khoản giảm đúng |
| Incoming payment | Quy tắc gán tham chiếu và cách xử lý trả một phần | RC-08 không bị coi là thanh toán đủ |
| Giao tiếp | Nhận dạng sự kiện và kiểm tra phát lại | Gửi lại DL-82/RT-08 không đổi số lượng hoặc số tiền |

### 4.1. Xác định giá và kiểm tra tài khoản

Người học ghi điều kiện giá nào thực sự được chọn, ngày hiệu lực, tiền tệ, đơn vị giá và căn cứ xác định. Không chỉ chụp màn hình tổng tiền rồi bỏ qua giá từng chiếc.

SAP dùng pricing procedure và condition technique để xác định các thành phần giá. Việc xác định procedure liên quan sales area cùng dữ liệu pricing của khách và chứng từ. Xem [Pricing Process Flow](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/4a8202f3e6425752e10000000a421937.html).

Trong bài thử:

- Giá bán giữ nguyên 160.000 đồng/chiếc ở đơn, hai phần giao và phần trả.
- Không sinh chiết khấu, thuế hoặc phụ phí bán ngoài đề.
- Giữ bản phân tích giá trước khi tiếp tục nếu giá hệ thống khác giá đề.
- Không sửa tay giá trị FI sau billing để che lỗi pricing.
- Thử dữ liệu giá không hợp lệ trên bản sao riêng, không làm hỏng SO-08 chính.

Xác định tài khoản doanh thu phải được kiểm chứng bằng kết quả journal entry, không chỉ bằng tên account key. SAP mô tả tìm tài khoản doanh thu dựa trên dữ liệu như nhóm tài khoản khách/sản phẩm và account key. Xem [Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html).

Không mặc định số tài khoản theo một hệ thống tài khoản quốc gia. Bài này dùng tên kinh tế như “doanh thu”, “phải thu”, “hàng tồn”, “giá vốn”, còn số G/L phải lấy từ cấu hình thử đã được duyệt.

### 4.2. Quy tắc gom hóa đơn

Chọn billing theo delivery cho hàng lưu kho của ca này. Số lượng billing phải truy từ các delivery đã đủ điều kiện, giá bán phải khớp điều kiện có hiệu lực của giao dịch. SAP có các cơ chế order-related và delivery-related billing; không dùng đơn bán làm nguồn thay thế khi delivery chưa hợp lệ. Xem [Billing Document Creation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e322becd165844e5868e590bc8efafaf/6ea89f4943e94ba082090dc4b5df126b.html).

Hai delivery cùng khách chưa đủ để bảo đảm một hóa đơn. Cần kiểm tra các trường liên quan tách/gom như ngày billing, bên trả tiền, điều kiện thanh toán và dữ liệu header/copying có tác động trong cấu hình cụ thể.

SAP hỗ trợ billing convergence khi các tiêu chí liên quan phù hợp và có cơ chế phân tích split. Xem [Billing Document Split and Convergence](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/e8ff2732c8bd412a9d52f5b64e75a8f9.html).

Nếu hệ thống sinh hai invoice:

1. Dừng trước khi phát hành đầu ra hoặc ghi nhận tiếp không kiểm soát.
2. Chạy phân tích split phù hợp edition.
3. Xác định trường khác nhau và phân biệt lỗi dữ liệu với yêu cầu nghiệp vụ có chủ ý.
4. Sửa nguồn hoặc cấu hình trên phạm vi được phép; không gộp số bằng một bút toán FI thủ công rồi tuyên bố đã đạt một AR-08.
5. Chỉ tạo lại sau khi có phương án xử lý các chứng từ đã phát sinh, không để hai invoice cũ và một invoice mới cùng có hiệu lực.

## 5. Phân quyền và bằng chứng tối thiểu

| Vai trò thử | Được làm | Không được tự làm |
|---|---|---|
| Nhân viên bán hàng | Tạo/kiểm tra SO-08, xem tình trạng xử lý | Gỡ chặn tín dụng của chính giao dịch vượt hạn mức |
| Kho | Xác nhận lấy, xuất và nhận hàng trả theo chứng từ | Tự tạo khoản giảm công nợ |
| Người xử lý trả hàng | Đối chiếu nguồn và đề nghị xử lý RT-08 | Ghi nhận trả vượt lượng có bằng chứng |
| Billing | Lập AR-08, CM-08 khi đủ điều kiện | Bỏ qua lỗi kế toán hoặc nhân đôi khoản giảm |
| FI-AR | Ghi tiền RC-08, đối chiếu tài khoản khách | Xóa phần nợ còn lại để làm số dư bằng 0 |
| Trưởng tín dụng | Quyết định giải phóng có bằng chứng khi cần | Dùng quyết định của ca thử để thay đổi ca chính |
| Người kiểm thử | Thu thập kết quả và ghi sai lệch | Sửa trực tiếp bảng dữ liệu SAP để ép trạng thái |

Mỗi bằng chứng nên chứa: hệ thống/client, thời điểm lấy, người thực hiện, mã nghiệp vụ, số hệ thống, trạng thái và các chứng từ trước/sau.

Tắt hoặc chuyển hướng output tự động sang nơi thử được phê duyệt. Một thao tác tạo billing có thể kéo theo đầu ra tùy cấu hình; nghiệm thu dữ liệu không đòi gửi hóa đơn ra ngoài.

## 6. Thực hiện chu trình chính

### 6.1. Chốt điểm bắt đầu

Trước SO-08, xác nhận đã có 100 chiếc lô L8 qua GR-81/GR-82. Đọc tồn thực tế theo HU và vị trí, không chỉ đọc tổng plant.

Đối chiếu kỳ hạch toán tháng 06 còn mở trong môi trường thử. Ngày chứng từ, ngày nghiệp vụ, posting date và giờ nhận thông điệp phải được ghi riêng khi khác nhau.

Lập bảng ánh xạ trống:

| Mã nghiệp vụ | Đối tượng hệ thống | Số thực tế | Tiền nhiệm | Trạng thái |
|---|---|---|---|---|
| SO-08 | Sales order | Người học điền | Yêu cầu KH-08 | Chưa chạy |
| DL-81 | Outbound delivery | Người học điền | SO-08 | Chưa chạy |
| DL-82 | Outbound delivery | Người học điền | SO-08 | Chưa chạy |
| AR-08 | Billing + journal entry | Người học điền | DL-81 và DL-82 | Chưa chạy |
| RT-08 | Returns và chứng từ kho liên quan | Người học điền | Nguồn 5 chiếc từ DL-82 | Chưa chạy |
| CM-08 | Credit memo + journal entry | Người học điền | RT-08/AR-08 theo quy trình | Chưa chạy |
| RC-08 | Incoming payment + tham chiếu | Người học điền | AR-08 | Chưa chạy |

Mã AR-08 là nhãn nghiệp vụ, không có nghĩa SAP bắt buộc cấp cùng một số cho billing document và accounting document.

### 6.2. Tạo và kiểm tra SO-08 ngày 09/06

Nhập đúng KH-08, HH-08, 75 chiếc, VND, giá 160.000 đồng/chiếc. Kiểm tra dữ liệu đối tác, địa chỉ, plant, shipping, khả dụng, delivery block và billing block.

Xác nhận điều kiện giao từng phần cho phép giao 50 rồi 25. Không bật quy tắc giao đủ một lần làm mất khả năng thực hiện đề.

Lưu đơn, ghi số thực tế và trạng thái. Tại mốc này chưa được kết luận đã có doanh thu hay tiền thu. Hạn mức còn dùng 13.000.000 phải được so với giá trị giao dịch theo quy tắc credit check của mô hình thử, không cộng thêm khoản nợ cũ của ca tín dụng độc lập.

Khi thay đổi đơn sau đó, kiểm tra lại nhu cầu và các trạng thái liên quan. Không tạo đơn thứ hai để sửa một giá hoặc số lượng sai mà quên đóng giao dịch cũ.

### 6.3. Delivery DL-81: 50 chiếc ngày 10/06

1. Tạo delivery với tham chiếu SO-08, chọn đúng lượng 50.
2. Đối chiếu lô L8, A01 và HU-81.
3. Thực hiện các bước kho mà mô hình thử yêu cầu.
4. Chỉ ghi xuất khi điều kiện kho và quyền xử lý đã đạt.
5. Ghi số material document/journal entry nếu hệ thống tạo, cùng ngày hạch toán.
6. Kiểm tra lượng còn phải giao của đơn và trạng thái từng item.

Không nhầm picking confirmation với post goods issue. Lấy hàng xong không phải lúc nào cũng đã giảm tồn kế toán; bằng chứng phải cho thấy bước nào đã thực sự hoàn tất.

### 6.4. Delivery DL-82: 25 chiếc ngày 11/06

Làm tương tự với A02 và HU-82, lượng 25. Nhận lại tác vụ quét có cùng định danh phải được nhận biết là bản gửi lặp.

Quy tắc kiểm soát giao tiếp cần thể hiện:

- Khóa nghiệp vụ của tác vụ, item và nguồn gửi.
- Payload hoặc phiên bản được đối chiếu khi cùng khóa.
- Kết quả xử lý lần đầu có thể tra lại.
- Trạng thái nhận tin tách khỏi trạng thái ghi nghiệp vụ thành công.
- Cùng khóa nhưng nội dung thay đổi phải thành ngoại lệ, không âm thầm cộng thêm.

Đây là yêu cầu của thiết kế tích hợp bài tập, không phải lời khẳng định rằng mọi giao diện SAP tự chống trùng chỉ vì có trường reference.

Phiếu xuất của kho thuê ngoài đến ERP lúc 07:30 ngày 12/06. Trước billing 08:00, người học phải chứng minh DL-82 đã được khớp và đạt trạng thái cần thiết trong ERP. Dùng ngày xuất thực 11/06 làm căn cứ nghiệp vụ, nhưng mọi posting/backposting chỉ thực hiện qua chức năng được phép, trong kỳ mở và đúng quy tắc của môi trường.

Không tự gán giờ nhận tin thành giờ xuất mới; không tạo DL-82 thứ hai; không vượt qua trạng thái chưa xử lý để kịp mốc billing.

### 6.5. Billing AR-08 lúc 08:00 ngày 12/06

Chọn hai delivery hợp lệ để tạo một invoice AR-08 theo cấu hình đã kiểm chứng.

Trước khi lưu, đối chiếu:

- Hai nguồn DL-81/DL-82, không trùng nguồn.
- Tổng quantity được billing đúng bằng quantity của các nguồn được chọn.
- Giá bán và tiền tệ không bị xác định lại sai.
- Không có thuế, chiết khấu hay freight bán được thêm ngoài đề.
- Không có lượng chưa giao được đưa vào chỉ vì SO-08 có 75 chiếc.
- Tách/gom tài liệu đúng kỳ vọng.

Sau khi lưu, kiểm tra cả billing status và **accounting transfer/status**. Billing đã tồn tại nhưng lỗi xác định tài khoản chưa giải quyết không phải một khoản phải thu đã hoàn chỉnh ở FI.

Document flow phải nối được delivery, invoice và journal entry. Đối chiếu số tiền của subledger khách với G/L đối chiếu, không cộng cả hai vào tổng phải thu vì chúng biểu diễn cùng giá trị ở hai lớp báo cáo.

### 6.6. Trả 5 chiếc lúc 10:00 ngày 12/06

Lập RT-08 với tham chiếu đủ để truy 5 chiếc về DL-82 và AR-08. Người học chọn quy trình returns thực sự được môi trường hỗ trợ, không trộn các trạng thái của quy trình đơn giản với advanced returns.

Ca này yêu cầu nhận lại hàng và xác nhận đủ điều kiện bán trước khi hoàn tất giảm tiền. Kiểm tra lô L8, nhập về A02, tạo/ghi nhận HU-RT08 riêng. Không nhập 5 chiếc vào HU-82 rồi làm mất nguồn gốc kiện trả.

SAP có các biến thể returns, có thể gồm returns order, nhận hàng, kiểm tra và credit memo; cách quyết định bồi hoàn phụ thuộc quy trình. Xem [Customer Returns Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/ef17554b70b946e588cf4fb378fa4622.html). Trình tự kiểm soát của bài là lựa chọn nghiệp vụ thử, không phải quy tắc cố định của mọi bản SAP.

Lập CM-08 đúng 5 chiếc theo giá bán gốc, không dùng giá mua để giảm phải thu. Theo dõi credit memo đã được ghi FI hay mới là request. Yêu cầu trả hàng, credit memo request và credit memo đã hạch toán là ba mức chứng từ khác nhau.

Gửi lại RT-08 giữ nguyên mã. Tra kết quả lần đầu; không tạo HU mới, receipt mới hoặc CM thứ hai. Nếu phát hiện một lần xử lý dở dang, phục hồi từ bước còn thiếu theo chứng từ đã có; không phát lại cả chuỗi một cách mù quáng.

Trả hàng không tự tạo nghĩa vụ giao bù. SO-08 đã giao đủ 75; nếu không có yêu cầu thay thế được duyệt, không tự mở thêm 5 chiếc phải giao.

### 6.7. Thu RC-08 ngày 20/06

Xác định đúng khách KH-08, 8.000.000 VND, ngày, tài khoản tiền/bank clearing được mô hình thử dùng và tham chiếu AR-08.

Chọn một cách xử lý trả không đủ ngay từ thiết kế:

| Cách | Điều phải thể hiện | Điều không được kết luận |
|---|---|---|
| Partial payment | Dòng tiền trả một phần liên kết invoice; các khoản gốc/đối ứng có thể còn mở | Invoice đã được trả đủ chỉ vì có một payment |
| Residual item | Bù trừ các khoản được chọn rồi lập khoản còn lại với dấu vết về invoice gốc | Khoản mới là doanh thu bán hàng phát sinh thêm |

SAP phân biệt hai cơ chế này qua cách giữ hoặc bù trừ các khoản còn mở. Xem [Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html) và [KBA 3399348](https://userapps.support.sap.com/sap/support/knowledge/en/3399348).

**Biến thể chính của bài:** dùng partial payment; trước điểm kiểm tra chưa bù trừ riêng AR-08 với CM-08. Giữ tham chiếu của cả credit memo và khoản thu. Khi đó phải đọc **số dư thuần** của tập khoản mở liên quan, không đọc riêng mệnh giá AR-08 rồi bỏ qua các dòng Có.

Nếu môi trường được giao yêu cầu residual item, chạy trên bản sao độc lập và ghi rõ các khoản được clearing, số chứng từ clearing, khoản còn lại và liên kết về AR-08. Không trộn danh sách open item của hai biến thể để đòi cùng số dòng.

Không dùng khoản dung sai, write-off, chiết khấu hoặc tài khoản chênh lệch để xóa phần khách chưa trả. Không giả lập một khoản thu bổ sung ngoài RC-08 trong ca chính.

## 7. Mẫu bằng chứng và phép kiểm độc lập

### 7.1. Bảng số lượng theo mốc

Người học tự điền các ô trước khi xem đáp án:

| Mốc | Tổng nhập mua | Tổng xuất cho khách | Tổng nhận trả | Tồn vật lý L8 | Còn giao của SO-08 |
|---|---:|---:|---:|---:|---:|
| Sau GR-82 | ... | ... | ... | ... | Chưa có SO |
| Sau SO-08 | ... | ... | ... | ... | ... |
| Sau DL-81 | ... | ... | ... | ... | ... |
| Sau DL-82 | ... | ... | ... | ... | ... |
| Sau RT-08 | ... | ... | ... | ... | ... |
| Sau gửi lại RT-08 | ... | ... | ... | ... | ... |

Tách cột tồn khả dụng nếu còn hàng đang kiểm/chờ giải phóng. Không ép “vật lý” bằng “khả dụng” trong mọi trạng thái.

### 7.2. Bảng chứng từ phải thu

| Dòng | Nguồn | Mệnh giá Nợ/Có | Đã ghi FI? | Open/cleared | Liên kết invoice |
|---|---|---:|---|---|---|
| Invoice | AR-08 | Người học điền | ... | ... | ... |
| Credit memo | CM-08 | Người học điền | ... | ... | ... |
| Incoming payment | RC-08 | Người học điền | ... | ... | ... |

Quy ước Nợ khách là tăng phải thu, Có khách là giảm phải thu. Báo cáo theo signed amount phải dùng thống nhất, không cộng trị tuyệt đối của ba dòng.

### 7.3. Các kiểm tra không đổi khi phát lại

Ghi ảnh/bản xuất trước và sau mỗi lần thử:

- Tổng outbound quantity theo khóa DL-82.
- Số material document có hiệu lực của cùng tác vụ xuất.
- Tổng returns quantity theo RT-08.
- Số HU gắn RT-08 và số credit memo có hiệu lực.
- Doanh thu thuần, phải thu thuần, số receipt có hiệu lực.

Một log báo “duplicate” chưa đủ nếu dữ liệu vẫn đã tăng. Ngược lại, một thông điệp nhận lần hai không nhất thiết là lỗi nếu kết quả nghiệp vụ chỉ tồn tại một lần và có dấu vết trả lại.

## 8. Ca kiểm thử âm trên bản sao riêng

Đặt lại dữ liệu giữa các nhánh. Không đưa nợ cũ, sự kiện thu mới hoặc số hàng của các nhánh này vào ca SO-08.

### 8.1. Chặn tín dụng SO-CR08

Dữ liệu độc lập:

- Hạn mức KH-08 là 13.000.000 đồng.
- Nợ cũ 2.000.000 đồng, chưa có đơn đang giữ hạn mức.
- SO-CR08 trị giá 12.000.000 đồng.
- Sau đó đối chiếu khoản trả nợ cũ 1.500.000 đồng; trưởng tín dụng phê duyệt REL-08.

Yêu cầu người học:

1. Tính tổng sử dụng dự kiến và phần vượt trước phê duyệt.
2. Chứng minh giao bị chặn và nhân viên bán không tự gỡ.
3. Đối chiếu khoản trả nợ cũ trước khi chạy lại kiểm tra.
4. Lưu quyết định REL-08, người phê duyệt và phạm vi hiệu lực.
5. Khi chuyển từ đơn/delivery sang invoice, kiểm tra cùng nghĩa vụ không bị cộng hai lần.

SAP cho phép credit check theo check rule và có thể chặn bước xử lý; người quản lý tín dụng có trách nhiệm quyết định sau kiểm tra. Xem [Credit Check](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/811174d486d74c709469ef3d36f9b7bb.html). Đây không phải chỉ việc tăng hạn mức cho đến khi đơn đi tiếp.

Credit exposure có nhiều nhóm, phản ánh đơn, giao và phải thu trong các thời điểm khác nhau. Cần đọc số dư có hiệu lực theo cấu hình và thời điểm cập nhật, không cộng cơ học mọi ảnh chụp lịch sử. Xem [Credit Exposure Category](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4afbe04131d54863868d5afd7c6d6ba3.html).

### 8.2. Bán chiếc cuối: POS-08 và WEB-08

Bản sao chỉ còn 1 chiếc khả dụng ở K01, chưa giữ chỗ, không cho tồn âm. POS-08 và WEB-08 cùng yêu cầu 1 chiếc lúc 09:00.

Môi trường thử chốt POS-08 trước. Kiểm tra tồn vật lý, lượng giữ và khả dụng sau lần chốt đầu; WEB-08 phải chờ, chưa giao và chưa thu tiền.

Gửi lại POS-08 không tăng lượng giữ. Xuất đúng một lần rồi thử phát lại. Khôi phục dữ liệu và cho WEB-08 thắng trước để kiểm tra tính đối xứng.

Nếu hủy đơn thắng trước xuất, phải giải phóng đúng lượng giữ trước khi cấp cho đơn chờ. Người học cần kiểm tra cơ chế phối hợp giữa kênh bán và nguồn tồn; một ảnh ATP trước giao dịch không đủ chứng minh không bán trùng khi hai yêu cầu cạnh tranh.

### 8.3. Thiếu điều kiện kế toán hoặc tham chiếu

| Phép thử riêng | Kết quả cần chứng minh |
|---|---|
| Thiếu mapping tài khoản doanh thu trong bản cấu hình thử | Có lỗi chẩn đoán được; không báo FI-AR hoàn tất |
| Delivery nguồn chưa đủ trạng thái | Chặn billing hoặc giữ ngoại lệ theo cấu hình, không tự bỏ qua |
| Hai delivery khác trường header gây split | Có phân tích nguyên nhân; không giả định gom chỉ vì cùng KH |
| Credit memo request chưa hạch toán | Không tính request như một khoản Có FI đã có hiệu lực |
| RC-08 thiếu tham chiếu hoặc sai khách | Không tự bù vào invoice gần nhất chỉ vì số tiền giống |
| Cùng RT-08 nhưng payload đổi từ 5 sang 6 | Cần xử lý xung đột, không nhận thành lần trả mới |
| Phát lại receipt sau khi đã có RC-08 | Không thêm tiền lần hai; tra kết quả và chứng từ đã ghi |
| Thuế bị bật ngoài chủ đích ca chính | Dừng và làm rõ cấu hình thử; không chỉnh tay total |

Không tắt kiểm soát trên hệ thống dùng chung để tạo lỗi. Chỉ dùng bản sao hoặc dữ liệu thử được quản trị cho phép.

## 9. Tự đối chiếu sau khi hoàn thành

Phần này là đáp án kiểm soát, nên mở sau khi đã lập bảng dự kiến và thu bằng chứng.

### 9.1. Lượng và giá trị bán

| Chỉ tiêu | Kết quả |
|---|---:|
| Giá trị SO-08 | 75 × 160.000 = 12.000.000 đồng |
| Phần DL-81 | 50 × 160.000 = 8.000.000 đồng |
| Phần DL-82 | 25 × 160.000 = 4.000.000 đồng |
| AR-08 trước trả hàng | 12.000.000 đồng |
| CM-08 | 5 × 160.000 = 800.000 đồng |
| Doanh thu thuần | 12.000.000 − 800.000 = 11.200.000 đồng |
| RC-08 | 8.000.000 đồng |
| Phải thu thuần còn lại | 12.000.000 − 800.000 − 8.000.000 = 3.200.000 đồng |

AR-08 lúc 08:00 phải là 12.000.000, không phải 11.200.000: hàng trả và CM-08 đến sau lúc 10:00. Không sửa ngược hóa đơn ban đầu chỉ để báo cáo cuối ngày trông ngắn hơn.

Trong mô hình kế toán giản lược của bài, billing và credit memo tạo/giảm khoản phải thu và doanh thu. Ngày ghi nhận doanh thu trên hệ thống thực phải phù hợp mô hình kế toán được triển khai, không suy một quy tắc ghi nhận doanh thu áp dụng cho mọi hợp đồng chỉ từ ngày giao hay ngày invoice.

### 9.2. Tồn theo vị trí và HU

| Mốc | HU-81/A01 | HU-82/A02 | HU-RT08/A02 | Tổng |
|---|---:|---:|---:|---:|
| Sau hai lần nhập | 60 | 40 | 0 | 100 |
| Sau DL-81 | 10 | 40 | 0 | 50 |
| Sau DL-82 | 10 | 15 | 0 | 25 |
| Sau RT-08, hàng đã được giải phóng | 10 | 15 | 5 | 30 |
| Sau phát lại RT-08 | 10 | 15 | 5 | 30 |

Cân bằng lượng: 100 − 75 + 5 = 30 chiếc. Còn giao của SO-08 sau hai lần giao là 0; trả hàng không tự biến thành 5 chiếc giao bù.

Tổng lượng bán thuần là 70, nhưng tổng lượng đã giao lịch sử vẫn là 75 và lượng đã nhận trả là 5. Không xóa lịch sử delivery để biến 75 thành 70.

### 9.3. Giá vốn và cước

Trước cước mua, giá vốn xuất 75 chiếc theo giá mua mẫu là 7.500.000 đồng; nhận lại 5 chiếc tương ứng 500.000, nên giá vốn thuần ban đầu 7.000.000 và tồn 3.000.000.

IN-08 ngày 15/06 phân bổ 1.000.000 cho toàn bộ 100 chiếc, tức 10.000 đồng/chiếc. Theo giả định phân bổ của đề:

- Cước thuộc 70 chiếc bán thuần: 700.000 đồng.
- Cước thuộc 30 chiếc tồn: 300.000 đồng.
- Giá vốn thuần sau phân bổ: 7.700.000 đồng.
- Tồn sau phân bổ: 3.300.000 đồng.
- Lãi gộp: 11.200.000 − 7.700.000 = 3.500.000 đồng.

Đây là kết quả kiểm soát của giả định bài tập. Không khẳng định mọi phương pháp định giá SAP đều tự phân bổ lại hàng đã bán theo đúng số này nếu chưa cấu hình và kiểm chứng.

Cước giao cho khách được chấp nhận sau điều chỉnh là 1.100.000 đồng, ghi chi phí bán hàng riêng. Khoản này không tăng giá nhập, không tự tăng AR-08 và chưa được chi trong ca chính. Nếu xem kết quả sau cước bán thì còn 2.400.000 đồng. Không gọi 2.400.000 là lãi gộp của phép tính trên.

### 9.4. Khoản mở và clearing

Với biến thể partial payment đã chọn, chưa bù trừ riêng CM-08:

| Khoản liên quan | Nợ khách | Có khách |
|---|---:|---:|
| AR-08 | 12.000.000 | 0 |
| CM-08 | 0 | 800.000 |
| RC-08 | 0 | 8.000.000 |
| Tổng | 12.000.000 | 8.800.000 |

Số dư thuần là Nợ 3.200.000 đồng. Ba dòng có thể vẫn còn mở theo cách xử lý đã chọn. Không yêu cầu invoice gốc phải đổi mệnh giá thành 3.200.000.

Trong bản sao dùng residual item, phải giải thích được các chứng từ gốc đã clearing và khoản mới 3.200.000 còn mở. Hai hình thức có thể cho cùng số dư kinh tế nhưng khác lịch sử dòng mở và tham chiếu. Không chấp nhận chỉ sửa một cột báo cáo mà không có chứng từ tương ứng.

RC-08 là tiền **thu vào** 8.000.000. Dòng tiền thuần âm 3.000.000 trong toàn bộ bộ dữ liệu thương mại còn bao gồm các khoản chi mua hàng/cước mua ở nhánh khác; không đảo dấu RC-08 thành tiền chi để ép khớp tổng đó.

### 9.5. Hai ca độc lập

**Tín dụng:**

- Trước xử lý: 2.000.000 + 12.000.000 = 14.000.000, vượt hạn mức 1.000.000.
- Sau đối chiếu trả nợ cũ: 500.000 + 12.000.000 = 12.500.000.
- Còn sử dụng 500.000 sau quyết định phù hợp REL-08.
- Khi invoice thay phần nghĩa vụ giữ ở bước trước, không cộng thêm 12.000.000 lần nữa.

**Chiếc cuối:**

- Sau POS-08 giữ trước: vật lý 1, giữ 1, khả dụng 0.
- WEB-08 chưa giao/chưa thu.
- Sau xuất một lần: vật lý 0; phát lại không làm tồn âm.
- Nhánh khôi phục cho WEB-08 thắng phải đổi bên nhận, không đổi quy tắc chỉ một bên thắng.

## 10. Chẩn đoán sai lệch theo tầng

### Hóa đơn đúng nhưng FI-AR không thấy khoản nợ

Kiểm tra transfer status, journal entry, company code, khách và kỳ. Phân biệt chưa ghi FI với truy nhầm số chứng từ. Không giải quyết bằng cách ghi thêm một invoice thủ công.

### Tổng invoice thành 24.000.000

Tra cả billing due list và document flow. Kiểm tra nguồn đã được billing, bản ghi trùng và việc chạy lại sau lần đầu chưa nhận phản hồi. Xác định chứng từ nào có hiệu lực trước khi thực hiện quy trình hủy/điều chỉnh được phép.

### Tồn thành 5 hoặc 55 thay vì 30

Đối chiếu từng tác vụ: có xuất DL-82 hai lần, bỏ xuất DL-82 hoặc bỏ nhận trả không? Bắt đầu từ phép cân bằng lượng và số chứng từ kho, không sửa tổng tồn trực tiếp.

### Phải thu còn 4.000.000 thay vì 3.200.000

Kiểm tra CM-08 đã ghi FI chưa, có vào đúng KH-08 và cùng phạm vi lọc không. Credit memo request chưa hạch toán không được tính là đã giảm nợ.

### Phải thu bằng 0 sau RC-08

Tìm khoản write-off, phần tiền bị nhập sai, bù trừ ngoài phạm vi hoặc clearing sai khách. RC-08 không đủ trả hết nợ sau giảm hàng trả; trạng thái “đã thu đủ” là dấu hiệu cần giải thích, không phải thành công.

### Tồn đúng tổng nhưng sai HU

Tổng 30 không chứng minh đúng truy xuất. Đối chiếu 10/15/5 và HU-RT08. Nếu cần sửa chứng từ, dùng quy trình nghiệp vụ được hỗ trợ, bảo toàn dấu vết; không chỉnh cơ sở dữ liệu hoặc sửa lịch sử ảnh chụp.

## 11. Tiêu chí nghiệm thu

Chỉ đánh dấu đạt khi đồng thời có các bằng chứng sau:

- [ ] Ánh xạ đơn vị tổ chức, BP, product, UoM và kho hợp lệ cho hệ thống thử.
- [ ] Quyết định cấu hình có phép thử, người duyệt và dấu vết hoàn nguyên.
- [ ] SO-08 là 75 chiếc × 160.000, không phát sinh dữ kiện ngoài đề.
- [ ] Hai delivery 50/25 truy đúng lô, vị trí và HU; lượng còn giao bằng 0.
- [ ] DL-82 đến ERP muộn được khớp một lần, không tạo lần xuất mới.
- [ ] Một AR-08 có hai nguồn hợp lệ và FI-AR ghi 12.000.000.
- [ ] RT-08 nhận 5 chiếc vào HU-RT08 và CM-08 giảm 800.000.
- [ ] Phát lại picking và RT-08 không đổi lượng, tồn, doanh thu hoặc công nợ.
- [ ] RC-08 chỉ ghi một khoản thu 8.000.000, liên kết đúng invoice.
- [ ] Phải thu thuần còn 3.200.000; open item và clearing được giải thích đúng biến thể.
- [ ] Tồn cuối L8 là 30 chiếc, tách 10/15/5; giá trị sau phân bổ cước mua là 3.300.000 theo giả định đề.
- [ ] Phân biệt cước mua, cước bán, giá vốn và doanh thu; không cộng hai lần.
- [ ] Ca tín dụng và ca chiếc cuối có dữ liệu riêng, không làm đổi ca chính.
- [ ] Vai trò bán hàng không tự gỡ chặn tín dụng; output chỉ nằm trong phạm vi thử.
- [ ] Báo cáo phân biệt rõ thao tác thực tế, kết quả kỳ vọng, phần chỉ tra tài liệu và điểm chưa kiểm chứng.

Một báo cáo tốt không chỉ ghi “pass”. Nó cho người khác đi từ SO-08 qua hai delivery, AR-08, RT-08/CM-08 đến RC-08 và tự tính lại được số dư còn phải thu, đồng thời thấy rõ vì sao các thao tác gửi lặp không làm thay đổi kết quả.
