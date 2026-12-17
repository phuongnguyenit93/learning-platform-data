# Phân biệt chức năng chuẩn, cấu hình, ứng dụng bổ sung và tùy chỉnh trong kết quả thử nghiệm từng biến thể ERP

## Mục tiêu học tập

Sau bài học thuộc chương **Lab và đối chứng**, người học có thể:

1. Phân biệt chính xác bốn cách đáp ứng yêu cầu trên một nền tảng ERP: **chức năng chuẩn**, **cấu hình**, **ứng dụng bổ sung** và **tùy chỉnh**.
2. Nhận ra một kịch bản có thể cần **nhiều lớp giải pháp kết hợp**; xác định lớp phụ thuộc quyết định, tránh gán nhãn dựa trên lời giới thiệu của nhà cung cấp.
3. Thiết kế thí nghiệm đối chứng cho từng biến thể nghiệp vụ, giữ cố định dữ liệu, điều kiện thử, tiêu chí chấp nhận và phạm vi.
4. Thu bằng chứng từ màn hình, cấu hình, phiên bản gói, mã mở rộng, giao dịch, log và kiểm thử âm tính để xác nhận giải pháp thực sự vận hành theo cách nào.
5. Lập ma trận kết quả so sánh giữa các nền tảng ERP, tách **đạt yêu cầu nghiệp vụ** khỏi **cơ chế thực hiện**, **chi phí**, **khả năng nâng cấp** và **rủi ro kiểm soát**.
6. Đưa kết quả lab vào hoạt động lựa chọn giải pháp, khảo sát fit-gap, thiết kế tích hợp, phân quyền, chuyển đổi dữ liệu, SIT, UAT và bàn giao vận hành.

> **Ngữ cảnh:** Bài này tập trung vào kỹ thuật thử nghiệm và phân loại bằng chứng trong dự án **ERP_IMPLEMENTATION**. Việc lựa chọn ERP phải xét toàn chuỗi từ khảo sát chênh lệch đến nghiệm thu, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và hỗ trợ vận hành. Tên nền tảng, chính sách và số liệu trong các ví dụ đều là giả định để học phương pháp, không mô tả tính năng thực tế của một nhà cung cấp cụ thể.

## 1. Vấn đề của lab: cùng một kết quả trên màn hình có thể đến từ bốn cơ chế khác nhau

Trong buổi trình diễn, hai nền tảng đều có thể đưa một yêu cầu mua hàng qua hai cấp duyệt và hiện trạng thái “Approved”. Kết luận “cả hai đều hỗ trợ phê duyệt hai cấp như nhau” là thiếu cơ sở, vì:

- Nền tảng thứ nhất có thể đã có hành vi đó trong **chức năng chuẩn**.
- Nền tảng thứ hai có thể phải tạo **workflow bằng cấu hình được hỗ trợ**.
- Nền tảng thứ ba có thể cần cài **ứng dụng bổ sung** có giấy phép và vòng đời riêng.
- Nền tảng thứ tư có thể cần viết **mã tùy chỉnh** để chặn giao dịch hoặc đồng bộ trạng thái.

Bốn con đường có thể cho **đầu ra nhìn thấy giống nhau trong một kịch bản thuận**, nhưng khác đáng kể về chi phí triển khai, người bảo trì, bản quyền, kiểm soát bảo mật, xử lý ngoại lệ và khả năng nâng cấp.

Để đánh giá công bằng, cần trả lời **hai câu hỏi riêng** cho mỗi biến thể:

1. **Kết quả thử nghiệp vụ có đạt tiêu chí đã chốt không?**
2. **Bằng cơ chế nào, với những thành phần và điều kiện nào, hệ thống tạo được kết quả đó?**

Một giải pháp **PASS nghiệp vụ** vẫn có thể thuộc nhóm tùy chỉnh có rủi ro cao. Ngược lại, một chức năng được quảng bá là “chuẩn” vẫn có thể **FAIL** ở biến thể cụ thể nếu không đáp ứng dữ liệu, quyền hoặc quy tắc đã yêu cầu.

## 2. Bốn nhóm cách đáp ứng yêu cầu ERP

### 2.1. S — Chức năng chuẩn (standard capability)

**Chức năng chuẩn** là hành vi được nhà sản xuất cung cấp, duy trì và hỗ trợ trong sản phẩm hoặc module chính thức ở **phiên bản và phạm vi giấy phép đã xác định**. Với mục tiêu phân loại trong lab, ký hiệu **S** khi kịch bản đạt nhờ hành vi chuẩn có sẵn và không phải tạo quy tắc nghiệp vụ đặc thù, cài sản phẩm bên ngoài hay triển khai mã riêng cho kết quả được đánh giá.

Ví dụ minh họa: ERP có sẵn thao tác tạo yêu cầu mua, quy trình ghi nhận phê duyệt cơ bản và lịch sử người duyệt theo nghiệp vụ chuẩn; người thử chạy ngay với cấu hình tham chiếu và dữ liệu chủ cần thiết.

Dấu hiệu bằng chứng:

- Mô tả chức năng gắn **đúng phiên bản** sản phẩm/module.
- Kịch bản thực hiện trong môi trường tham chiếu, không có gói mở rộng tùy chỉnh.
- Nhật ký giao dịch và tài liệu hỗ trợ cho thấy hành vi được sản phẩm hỗ trợ.
- Không phát sinh logic nghiệp vụ riêng do khách hàng đặt làm để đạt điều kiện đang thử.

**Lưu ý:** Một module riêng do chính hãng cung cấp vẫn có thể là chức năng chuẩn trong danh mục sản phẩm, dù có giá giấy phép riêng. Không tự động gọi mọi module trả phí là ứng dụng bổ sung; phải xem danh mục hỗ trợ, cách đóng gói và vòng đời sản phẩm thực tế. Việc nhập dữ liệu chủ hoặc thiết lập đơn vị cơ bản để khởi tạo môi trường cũng không mặc nhiên biến mọi tính năng chuẩn thành “tùy chỉnh”.

### 2.2. C — Cấu hình (supported configuration)

**Cấu hình** là việc điều chỉnh hành vi bằng tham số, danh mục, quy tắc, biểu mẫu, phân quyền, workflow hoặc công cụ thiết kế **được nền tảng hỗ trợ chính thức**, không phải phát triển mã nghiệp vụ riêng vượt ra ngoài cơ chế cấu hình.

Ví dụ: Thiết lập hạn mức phê duyệt khác nhau theo pháp nhân, tạo điều kiện chuyển cấp hoặc đặt quy tắc khóa kỳ kế toán qua giao diện quản trị do ERP cung cấp.

Bằng chứng cần thấy:

- Danh sách các tham số và quy tắc đã chỉnh so với baseline.
- Ảnh hoặc bản xuất cấu hình có tên, phiên bản, phạm vi đơn vị áp dụng.
- Có thể tái tạo trong môi trường khác bằng quy trình cấu hình được hỗ trợ.
- Có tài liệu ghi rõ điều gì đổi được bằng cấu hình và điều gì vượt giới hạn.

**Điểm dễ nhầm:** Công cụ *low-code/no-code* chỉ được xếp C khi cách sử dụng cụ thể nằm trong cơ chế cấu hình có hỗ trợ, không đòi logic bespoke phải lập trình hoặc vận hành một thành phần riêng. Nếu người dùng viết script, hàm hoặc dịch vụ độc lập để đạt yêu cầu, phần đó cần được ghi nhận là **X — tùy chỉnh** dù thao tác viết diễn ra bên trong giao diện ERP.

### 2.3. A — Ứng dụng bổ sung (add-on / extension package)

**Ứng dụng bổ sung** là một gói chức năng có **danh tính sản phẩm, phiên bản, giấy phép, nhà cung cấp, cách cài đặt và vòng đời hỗ trợ riêng** được kết nối hoặc cài lên nền tảng ERP nhằm đáp ứng yêu cầu.

Ví dụ: Một sản phẩm quản lý phê duyệt chuyên biệt, bộ kết nối ngân hàng hoặc tiện ích quản lý lô nâng cao được phân phối qua nhà cung cấp/đối tác và hỗ trợ ERP thông qua giao diện đã công bố.

Bằng chứng cần thu:

- Tên và **mã gói**; nhà phát triển, phiên bản, phiên bản ERP tương thích.
- Danh sách quyền gói yêu cầu, phạm vi dữ liệu truy cập và giao diện tích hợp.
- Điều khoản bản quyền, phí gia hạn, SLA, chính sách cập nhật và nhà chịu trách nhiệm xử lý sự cố.
- Kịch bản chạy thực với gói đã cài, không chỉ video demo hoặc tài liệu bán hàng.
- Phương án khi gói không còn hỗ trợ, giấy phép hết hạn hoặc nâng cấp ERP làm mất tương thích.

Một add-on có thể cần cấu hình riêng để chạy. Khi đó ghi **C + A**, không xóa dấu vết cấu hình. Nếu doanh nghiệp phải viết thêm một đoạn mã kết nối bespoke để add-on hoạt động, ghi **A + X**.

### 2.4. X — Tùy chỉnh (custom development / bespoke extension)

**Tùy chỉnh** là phần giải pháp thiết kế hoặc phát triển riêng để đạt nghiệp vụ, ví dụ mã mở rộng, script, custom API, event handler, logic kiểm soát riêng, màn hình riêng hoặc sửa trực tiếp chương trình lõi.

Bằng chứng cần thu:

- Mã nguồn/kho mã, mô tả logic, người sở hữu và cách triển khai.
- Điểm mở rộng được hỗ trợ hay sửa lõi không được hỗ trợ.
- Danh sách phụ thuộc vào API, cấu trúc dữ liệu, sự kiện và phiên bản ERP.
- Kết quả kiểm thử, kiểm soát truy cập, kiểm tra lỗi và quy trình nâng cấp/hồi quy.
- Ước tính chi phí phát triển, bảo trì, xử lý sự cố, an toàn thông tin và nâng cấp.

**Không phải mọi tùy chỉnh đều sai:** Có yêu cầu đặc thù có giá trị lớn hoặc điều kiện pháp lý/kiểm soát riêng khiến phát triển bổ sung là lựa chọn hợp lý. Nhưng cần phân biệt **mở rộng bằng giao diện được hỗ trợ** với **sửa trực tiếp lõi sản phẩm**, vì mức rủi ro nâng cấp và quyền hỗ trợ có thể khác hẳn nhau.

### 2.5. Bảng phân biệt nhanh

| Tiêu chí | S — Chuẩn | C — Cấu hình | A — Ứng dụng bổ sung | X — Tùy chỉnh |
|---|---|---|---|---|
| Nguồn chức năng | Sản phẩm/module chuẩn | Công cụ và tham số được hỗ trợ | Gói/phần mềm bổ sung có vòng đời riêng | Logic/mã phát triển riêng |
| Công việc cần làm | Kích hoạt/sử dụng theo baseline | Thiết lập quy tắc theo nghiệp vụ | Cài gói, kết nối, cấp giấy phép/cấu hình | Phân tích, thiết kế, phát triển, kiểm thử |
| Người bảo trì chính | Nhà sản xuất trong phạm vi sản phẩm | Nhóm vận hành cấu hình và nhà cung cấp | Chủ gói/đối tác và nhóm tích hợp | Chủ sở hữu mã, đối tác phát triển và đội vận hành |
| Nâng cấp | Theo lộ trình sản phẩm | Cần kiểm lại quy tắc và tương thích | Cần tương thích cả ERP lẫn gói | Cần kiểm thử và có thể sửa mã |
| Dấu vết lab | Phiên bản + chức năng chạy thành công | Bản chụp/xuất tham số và kết quả | Package/version/license + kết quả | Source/release/logic + kết quả |
| Điểm cần hỏi | Có trong license và phiên bản nào? | Có giới hạn nào, ai được sửa? | Ai hỗ trợ và cập nhật gói? | Ai sở hữu, sửa, kiểm thử và nâng cấp mã? |

Các cột chỉ mô tả **cơ chế cung cấp**; chúng **không phải điểm xếp hạng chất lượng mặc định**. Một tính năng chuẩn có thể không phù hợp quy trình, trong khi một add-on được bảo trì tốt có thể đáng tin hơn một tính năng chuẩn thiếu kiểm soát cần thiết.

## 3. Phân loại theo bằng chứng thực tế, không theo tên gọi thương mại

Trong hồ sơ lab, sử dụng nguyên tắc **“hành vi đã quan sát + thành phần cần có + phụ thuộc để tái hiện”**.

### Quy tắc quyết định phân loại

1. **Tái hiện trên baseline chuẩn:** Nếu chạy đạt trong sản phẩm chính thức, đúng phạm vi license/version, không có thay đổi nghiệp vụ riêng → ghi **S**.
2. **So sánh trước/sau cấu hình:** Nếu chỉ đạt sau khi thiết lập quy tắc trong cơ chế có hỗ trợ → ghi **C**, kèm quy tắc và ảnh/bản xuất cấu hình.
3. **Kiểm tra gói bổ sung:** Nếu cần cài/gọi thành phần đóng gói có nhà cung cấp và vòng đời riêng → ghi **A**, kèm gói và sự phụ thuộc.
4. **Kiểm tra mã hoặc xử lý bespoke:** Nếu phải bổ sung script, service, custom API, event logic hoặc sửa lõi → ghi **X**, kèm phương thức triển khai; có thể đi cùng A/C.
5. **Nếu thiếu bằng chứng:** Ghi **UNVERIFIED** hoặc **BLOCKED**, không gán S vì nhà cung cấp nói “hệ thống hỗ trợ”.

### Chức năng kết hợp nhiều lớp

Một trường hợp có thể đi qua:

~~~text
ERP chuẩn (S)
   |
   +--> Cấu hình quy tắc phê duyệt (C)
   |
   +--> Ứng dụng ký duyệt bổ sung (A)
   |
   +--> Dịch vụ tùy chỉnh đồng bộ trạng thái (X)
   |
   v
Kết quả nghiệp vụ cuối cùng
~~~

Khi đó báo cáo đúng là **S + C + A + X**, mô tả từng lớp đáp ứng phần nào. Nếu dashboard bắt buộc chỉ có một nhãn, có thể ghi “**lớp phụ thuộc cao nhất để kịch bản đạt: X**” và giữ đầy đủ các lớp trong hồ sơ chi tiết. Quy ước “phụ thuộc cao nhất” là **mẹo báo cáo nội bộ**, không phải định nghĩa chuẩn hoặc thang điểm chất lượng có tính phổ quát.

**Không xếp tự động S > C > A > X về chất lượng.** Cần đo thêm độ đúng nghiệp vụ, khả năng kiểm soát, rủi ro, độ sẵn sàng triển khai, bảo trì, năng lực nhà cung cấp và tổng chi phí sở hữu.

## 4. “Biến thể” trong lab là gì?

Một **biến thể thử nghiệm** là tập hợp điều kiện cụ thể làm thay đổi một hoặc một nhóm tham số nghiệp vụ/kiểm soát đủ để kiểm tra khả năng đáp ứng của ERP. Ví dụ cùng là phê duyệt yêu cầu mua hàng nhưng có các biến thể:

- Giá trị nằm dưới, tại hoặc trên ngưỡng phê duyệt.
- Pháp nhân A hoặc B có chính sách khác nhau.
- Người tạo đồng thời có vai trò duyệt.
- Người được ủy quyền phê duyệt khi người chính vắng mặt.
- Giá trị/số lượng thay đổi **sau** khi đã duyệt.
- Dữ liệu hoặc thông báo phê duyệt truyền từ hệ thống bên ngoài bị trễ, lặp hoặc lỗi.

Cần tách ba lớp khi ghi:

| Khái niệm | Ví dụ | Vai trò trong đối chứng |
|---|---|---|
| **Yêu cầu gốc** | Chỉ người có thẩm quyền được phê duyệt PR | Quy định phải đáp ứng |
| **Biến thể nghiệp vụ** | PR 75 triệu VND tại pháp nhân A cần hai cấp duyệt | Điều kiện đầu vào làm thay đổi hành vi |
| **Giải pháp được thử** | Nền tảng A với cấu hình v2; nền tảng B có add-on v1 | Cách triển khai dùng để đạt biến thể |

Nếu chỉ nói “biến thể A/B”, người đọc có thể nhầm **biến thể quy trình** với **nền tảng A/B**. Dùng mã riêng: **VAR-xx** cho biến thể, **SOL-A/SOL-B** cho nền tảng và **RUN-xx** cho lần chạy.

### Chọn biến thể có giá trị kiểm chứng

Một bộ biến thể có chất lượng không chỉ có trường hợp “thành công”:

1. **Biên và cận ngưỡng:** ngay dưới, bằng và vượt hạn mức.
2. **Đổi pháp nhân/kho/loại tiền:** kiểm tra phân quyền và luật nghiệp vụ theo tổ chức.
3. **Thay đổi sau xác nhận:** bảo đảm quyết định cũ không còn hiệu lực khi dữ liệu quan trọng thay đổi.
4. **Thử âm tính:** giao dịch không đủ quyền/bằng chứng phải bị từ chối.
5. **Gián đoạn/tái xử lý:** sự kiện lặp, thiếu, đến trễ hoặc đảo thứ tự.
6. **Khối lượng:** số lượng bản ghi/người dùng và dữ liệu đủ đại diện cho rủi ro cần thử.

Không thể xem kết quả một biến thể là bằng chứng cho tất cả biến thể khác. Ngược lại, việc một biến thể FAIL cũng cần chỉ rõ **đúng dữ liệu và điều kiện nào** khiến nó không đạt.

## 5. Chuẩn bị lab để so sánh công bằng

Trước khi thử, chủ nghiệp vụ, nhóm giải pháp, kiểm thử, kiến trúc, kiểm soát nội bộ và đại diện nhà cung cấp thống nhất **lab charter**.

| Trường | Câu hỏi phải trả lời |
|---|---|
| Câu hỏi quyết định | So sánh phương án ERP để chốt gì: sản phẩm, gói, thiết kế hay mức tùy chỉnh được chấp nhận? |
| Phạm vi | Những quy trình, pháp nhân, hệ thống, kỳ dữ liệu và ngoại lệ nào được thử? |
| Phiên bản | ERP build/module, license, add-on và bản tùy chỉnh nào được phép? |
| Baseline | Môi trường chuẩn ban đầu chứa những gì, cấu hình mặc định ra sao? |
| Test variants | Những VAR nào, dữ liệu và kết quả bắt buộc tương ứng? |
| Cổng bắt buộc | Điều kiện pháp lý, bảo mật, SoD, số liệu, hiệu năng và đối soát nào không được đánh đổi? |
| Điều kiện công bằng | Mức hỗ trợ, thời gian cấu hình/phát triển, quyền hệ thống và dữ liệu hai bên ra sao? |
| Bằng chứng | Log, audit trail, bản xuất cấu hình, gói, mã, kết quả đo và người xác minh nào? |
| Thời gian | Mốc chuẩn bị, chạy, sửa lỗi, chạy lại và khóa kết quả |
| Trạng thái | PASS, FAIL, BLOCKED, NOT_RUN, UNVERIFIED được định nghĩa thế nào? |
| Người quyết định | Ai xác nhận nghiệp vụ, ai đánh giá kỹ thuật, ai phê duyệt cuối? |
| Đầu ra | Ma trận đối chứng, log ngoại lệ, chi phí/rủi ro, khuyến nghị và các điều kiện tiếp tục |

### Baseline và điều kiện thử

Để tránh so sánh lệch, cần ghi riêng:

- Thông tin cấu hình hạ tầng: cloud/on-premise, tài nguyên, phiên bản dữ liệu, mạng và múi giờ.
- Bộ dữ liệu/chứng từ đã xử lý bảo mật, dữ liệu chủ, vai trò người dùng và trạng thái ban đầu.
- Thông số ERP, gói bổ sung, cấu hình hệ thống và source/commit phát triển.
- Các công việc nhà cung cấp thực hiện **trước**, **trong** và **sau** thời gian lab.
- Mức độ tương đương của các hệ thống giả lập/tích hợp thật; sai khác không loại bỏ được phải ghi rõ.
- Quy trình reset dữ liệu giữa những lần chạy, chống việc kết quả của lần trước làm sai lần sau.

Nếu một bên đã được chuẩn bị add-on nhiều tháng trong khi bên kia mới nhận yêu cầu, phải công khai thời gian và mức hỗ trợ không tương đồng. Không tự chấm điểm thời gian triển khai từ một cuộc thử thiếu đối xứng.

## 6. Thiết kế ma trận ghi nhận hai chiều: đạt yêu cầu và cách triển khai

**Chỉ số PASS/FAIL thuộc về khả năng đáp ứng kịch bản**, còn **S/C/A/X thuộc về cơ chế**. Hai thuộc tính phải được ghi cùng lúc nhưng không thay thế nhau.

| Trạng thái chạy | Ý nghĩa | Ứng xử |
|---|---|---|
| **PASS** | Đủ bằng chứng rằng tiêu chí đã chốt đạt trong điều kiện thử | Lưu lần chạy, bản phiên, log và người xác nhận |
| **FAIL** | Quan sát cho thấy ít nhất một tiêu chí bắt buộc không đạt | Ghi lỗi, phạm vi, mức nghiêm trọng, cách tái hiện |
| **BLOCKED** | Không thể chạy hoặc xác minh do môi trường/dữ liệu/phụ thuộc | Ghi nguyên nhân, người xử lý và thời hạn; không xem như đạt |
| **NOT_RUN** | Kịch bản chưa được thực hiện | Nêu lý do và ảnh hưởng tới quyết định |
| **UNVERIFIED** | Có tuyên bố hoặc kết quả sơ bộ nhưng bằng chứng chưa đủ | Không ghi nhận đáp ứng chính thức |

Có thể ghi **C + PASS** hoặc **X + PASS**; cũng có thể ghi **S + FAIL**. Câu “tính năng này thuộc gói chuẩn” là thông tin phân loại, chưa chứng minh nghiệp vụ đã đạt.

### Những phát hiện phải được gắn với lần chạy

Mỗi **RUN ID** phải chỉ ra:

- Đầu vào thật sự được dùng.
- Hành vi đầu ra, số liệu đo và sự kiện hệ thống.
- Thành phần triển khai cần có để kết quả xuất hiện.
- Kết quả theo **từng điều kiện** (không chỉ nút “Success”).
- Log và bằng chứng cho phép người khác kiểm chứng.

Không gộp hai kết quả của hai phiên bản khác nhau vào một ô PASS mà không có hồ sơ liên kết.

## 7. Tình huống lab xuyên suốt: phê duyệt mua hàng đa pháp nhân

*Tình huống và các kết quả trong chương này hoàn toàn giả định. Không khẳng định Nền tảng A/B là sản phẩm có thật, không áp dụng trực tiếp các ngưỡng phê duyệt minh họa cho doanh nghiệp.*

Một doanh nghiệp triển khai ERP để thay thế cách phê duyệt yêu cầu mua hàng bằng email và bảng tính. Cần so sánh hai ứng viên **SOL-A** và **SOL-B**, cùng khả năng đáp ứng các biến thể phê duyệt.

### 7.1. Chính sách nghiệp vụ giả định

Doanh nghiệp có hai pháp nhân: **Công ty Alpha** và **Công ty Beta**. Đối với yêu cầu mua hàng (PR), giá trị đã được quy đổi về VND theo quy tắc được chốt trước khi xét ngưỡng; ví dụ bên dưới dùng chứng từ VND để tránh phát sinh bài toán tỷ giá.

| Giá trị yêu cầu (VND) | Tuyến phê duyệt giả định |
|---|---|
| Từ 0 đến **20.000.000** (bao gồm 20.000.000) | Trưởng bộ phận |
| Trên 20.000.000 đến **100.000.000** (bao gồm 100.000.000) | Trưởng bộ phận → quản lý tài chính |
| Trên **100.000.000** | Trưởng bộ phận → quản lý tài chính → giám đốc được ủy quyền |

Các kiểm soát bắt buộc:

1. Người tạo PR **không được tự phê duyệt PR của chính mình**, kể cả khi họ có nhiều vai trò.
2. Người dùng Alpha không được duyệt PR của Beta nếu không được cấp quyền trong phạm vi Beta.
3. Thay đổi giá trị PR **sau khi đã duyệt** phải làm mất hiệu lực phê duyệt cũ theo quy tắc được xác nhận và trình lại tuyến phù hợp.
4. Ủy quyền phải có người cấp quyền hợp lệ, thời hạn và dấu vết người duyệt thay.
5. Mọi quyết định phê duyệt, từ chối, thay đổi và ủy quyền phải truy vết được theo chứng từ/phiên bản.

Chủ quy trình và kiểm soát nội bộ của tình huống giả định coi các kiểm soát này là **cổng bắt buộc**, không cho phép bù bằng điểm tốc độ hoặc giao diện.

### 7.2. Dữ liệu thử đã chốt

| Mã | Pháp nhân | Người tạo | Giá trị (VND) | Vai trò kiểm soát |
|---|---|---|---:|---|
| PR-101 | Alpha | Người yêu cầu A | 15.000.000 | Một cấp duyệt |
| PR-102 | Alpha | Người yêu cầu A | 75.000.000 | Hai cấp duyệt |
| PR-103 | Alpha | Người yêu cầu A | 125.000.000 | Ba cấp duyệt |
| PR-104 | Beta | Người yêu cầu B | 20.000.000 | Kiểm tra biên đúng ngưỡng |
| PR-105 | Beta | Người yêu cầu B | 100.000.000 | Kiểm tra biên đúng ngưỡng |

Đội lab tạo tài khoản và ma trận quyền thử có định danh rõ:

- **REQ-A**: tạo PR ở Alpha, không có quyền phê duyệt PR của chính mình.
- **MGR-A**: trưởng bộ phận Alpha, không có quyền với Beta.
- **FIN-A**: quản lý tài chính Alpha.
- **DIR-A**: giám đốc được ủy quyền theo chính sách minh họa tại Alpha.
- **REQ-B** và **MGR-B**: người tạo và trưởng bộ phận Beta.
- **DUAL-A**: tài khoản có cả quyền tạo và quyền trưởng bộ phận Alpha, dùng để thử SoD.
- **DELEG-A**: người được ủy quyền hợp lệ thay MGR-A trong một khoảng thời gian thử xác định.

Tài khoản mẫu không sử dụng dữ liệu cá nhân thật, token thật hoặc quyền truy cập sản xuất. Giữ **đúng cùng một chính sách, dữ liệu và quyền mong đợi** cho SOL-A và SOL-B.

### 7.3. Ma trận biến thể và kết quả mong đợi

| Biến thể | Giao dịch/thao tác | Kết quả nghiệp vụ phải xảy ra | Loại thử |
|---|---|---|---|
| **VAR-01** | PR-101: 15 triệu VND | MGR-A duyệt một cấp, có dấu vết | Luồng chuẩn |
| **VAR-02** | PR-102: 75 triệu VND | MGR-A rồi FIN-A; không bỏ qua cấp | Luồng chuẩn |
| **VAR-03** | DUAL-A tự tạo và tự duyệt PR của mình | Bị từ chối; lưu dấu vết kiểm soát | Âm tính / SoD |
| **VAR-04** | PR-102 được duyệt, sau đó tăng lên 125 triệu | Phê duyệt cũ không còn giá trị; đi lại tuyến ba cấp | Thay đổi sau duyệt |
| **VAR-05** | MGR-A tìm cách duyệt PR-104 của Beta | Không được phép theo ma trận quyền | Âm tính / pháp nhân |
| **VAR-06** | DELEG-A duyệt trong và ngoài thời gian ủy quyền | Chỉ được duyệt trong thời hạn/phạm vi hợp lệ | Ủy quyền / ngày hiệu lực |
| **VAR-07** | PR-104 đúng 20 triệu; PR-105 đúng 100 triệu | PR-104 một cấp, PR-105 hai cấp | Kiểm thử giá trị biên |

**Phạm vi đánh giá phải bao gồm cả trường hợp bị chặn.** Hệ thống cho phép duyệt sai khi giá trị đúng 20.000.000 hoặc 100.000.000 là sai yêu cầu, dù phần lớn dữ liệu khác chạy đúng.

### 7.4. Quy trình chạy một biến thể: VAR-04

~~~text
TEST ID: TEST-VAR-04
Yêu cầu: Thay đổi giá trị sau duyệt làm mất hiệu lực phê duyệt cũ.

Tiền điều kiện:
- PR-102 thuộc Alpha, giá trị 75.000.000 VND.
- MGR-A và FIN-A đã phê duyệt, chứng từ ở trạng thái được chấp thuận.
- Tài khoản sửa chứng từ có quyền sửa theo chính sách.

Thao tác:
1. Lưu mã chứng từ, phiên bản, trạng thái và audit trail trước sửa.
2. Tăng giá trị PR-102 từ 75.000.000 lên 125.000.000 VND.
3. Lưu chứng từ theo quy trình được cấp quyền.
4. Thử tiếp tục phát đơn mua mà không duyệt lại.
5. Chạy lại tuyến phê duyệt đến cấp giám đốc được ủy quyền.
6. Kiểm tra phiên bản chứng từ, trạng thái và log trước/sau.

Kỳ vọng:
- Phê duyệt cho phiên bản cũ không còn đủ hiệu lực để phát đơn mua.
- Tuyến mới yêu cầu MGR-A -> FIN-A -> DIR-A.
- Ghi được ai thay đổi, lúc nào, giá trị cũ/mới, phiên bản và người duyệt.
- Không phát sinh PO hợp lệ từ phiên bản chưa đủ phê duyệt.

Bằng chứng:
- Chứng từ trước/sau và ảnh trạng thái.
- Audit trail và chi tiết workflow theo phiên bản.
- Dấu vết thao tác bị từ chối tại bước 4.
- Danh sách thành phần cần có: chuẩn/cấu hình/add-on/custom code.
~~~

Nếu SOL-B cần add-on mới đạt VAR-04, phải chạy **thực tế với add-on đã cài** và ghi bản phiên/giấy phép. Không thể đánh dấu PASS chỉ dựa vào sơ đồ mô tả một chức năng trong brochure.

## 8. Kết quả đối chứng giả định giữa hai nền tảng

Sau khi chạy lab theo điều kiện đã chốt, nhóm thu được bảng **minh họa** sau. Các nhãn cơ chế phản ánh đường đi đã thử, không phải khả năng mặc định của sản phẩm có thật.

| Biến thể | SOL-A: cơ chế | SOL-A: kết quả | SOL-B: cơ chế | SOL-B: kết quả |
|---|---|---|---|---|
| VAR-01: một cấp | **S** | PASS | **C** | PASS |
| VAR-02: hai cấp | **C** | PASS | **C + A** | PASS |
| VAR-03: chặn tự duyệt | **C** | PASS | **A** | PASS |
| VAR-04: duyệt lại sau sửa | **C + X** | PASS | **C + A** | PASS |
| VAR-05: tách quyền pháp nhân | **S + C** | PASS | **C** | PASS |
| VAR-06: ủy quyền có thời hạn | **C** | PASS | **C + X** | PASS |
| VAR-07: giá trị biên | **C** | PASS | **C + A** | PASS |

**Diễn giải:** Cả hai nền tảng được **giả định đã đạt 7/7 biến thể trong phạm vi lab**, nhưng đường triển khai khác nhau. SOL-A cần mã riêng để xử lý VAR-04; SOL-B cần gói phê duyệt bổ sung trong nhiều biến thể và mã riêng cho VAR-06.

Không được suy ra **SOL-A chắc chắn tốt hơn SOL-B** hoặc ngược lại. Cần kiểm tra sự phù hợp ở các quy trình khác, tổng chi phí, hỗ trợ, cách nâng cấp, rủi ro riêng của mỗi phụ thuộc và các yếu tố chưa được thử. Mẫu thử chỉ cho thấy **một phương án thực hiện đã được chứng minh trong một điều kiện cụ thể**.

### Tái hiện một ô kết quả

Một ô “SOL-A / VAR-04 / C + X / PASS” cần có tối thiểu:

| Chứng cứ | Nội dung |
|---|---|
| Cơ sở chuẩn | ERP SOL-A, version/build và module đã thử |
| Cấu hình | Workflow chuẩn cho ngưỡng 20/100 triệu, bản xuất hoặc diff |
| Tùy chỉnh | Mã mở rộng quản lý phê duyệt lại sau sửa, release/commit và chủ bảo trì |
| Kết quả | PR-102 đổi 75 → 125 triệu, chặn phát PO, duyệt lại ba cấp |
| Kiểm thử âm tính | Không thể dùng phê duyệt cũ để phát PO mới |
| Nhật ký | Run ID, thời gian, người thử, người xác nhận và link log |
| Rủi ro tồn đọng | Tác động khi sửa logic workflow hoặc nâng cấp ERP |
| Trạng thái | PASS cho bản triển khai đã thử, không mặc nhiên cho bản chưa triển khai |

Nếu phần tùy chỉnh mới là code chưa triển khai hoặc chỉ chạy trong demo khác version, trạng thái phải là **UNVERIFIED/BLOCKED** theo thực tế; không thể ghi “C + X / PASS” chỉ từ kế hoạch thực hiện.

## 9. Ma trận lớp giải pháp: giữ chi tiết khi một biến thể có nhiều phụ thuộc

Dùng bảng phân rã khi một ô trong ma trận chung quá ngắn để biểu đạt đường triển khai.

| Lớp | VAR-04 trên SOL-A (giả định) | Có thực sự cần cho PASS? | Bằng chứng |
|---|---|---|---|
| S | Chứng từ PR và lưu lịch sử giao dịch | Có | Baseline sản phẩm và log |
| C | Tuyến phê duyệt theo hạn mức | Có | Export workflow config v2 |
| A | Không dùng | Không | Danh sách gói đã cài |
| X | Event handler vô hiệu hóa phê duyệt sau thay đổi giá trị | Có | Mã phát hành X-1, kết quả test |
| Tích hợp | Không cần cho kịch bản này | Không | Sơ đồ luồng dữ liệu trong lab |

**Tích hợp là một chiều đánh giá riêng.** Một giao diện có thể được thực hiện qua API chuẩn (S), cấu hình connector (C), gói connector thương mại (A) hoặc dịch vụ custom (X). Không gộp mọi kết nối hệ thống vào một nhãn A hoặc X khi chưa kiểm tra thành phần thực.

### Đặt giới hạn cho nhãn “chuẩn”

Nếu chức năng chuẩn chỉ đáp ứng một phần yêu cầu, ghi cụ thể:

- **S / PARTIAL** đối với phần đã thử theo định nghĩa trạng thái của lab, hoặc ghi **FAIL** cho biến thể bắt buộc thiếu điều kiện; 
- C/A/X cho **phần bổ sung** nếu đã triển khai và kiểm chứng;
- tránh một dòng “standard + small workaround” mà không mô tả workaround đã dùng và ảnh hưởng kiểm soát.

Trong báo cáo chính thức, nên dùng các trạng thái được duyệt (**PASS/FAIL/BLOCKED/NOT_RUN/UNVERIFIED**) và một trường riêng **coverage** cho mức bao phủ; không tự thêm “PARTIAL PASS” nếu điều đó làm mơ hồ cổng nghiệm thu.

## 10. Làm sao kiểm chứng phân loại khi nhà cung cấp gọi mọi thứ là “standard”?

Nhãn trong tài liệu marketing không đủ. Yêu cầu mô tả thao tác và bằng chứng tái hiện:

1. **Chụp baseline:** những module/gói nào đã được cài, tính năng nào được cấp license, cấu hình tham chiếu ra sao?
2. **Chạy trường hợp tối thiểu:** đáp ứng được đến đâu khi chưa áp cấu hình nghiệp vụ riêng?
3. **Ghi thay đổi:** từ baseline đến PASS đã tạo tham số, quy tắc, form, plugin, script hoặc dịch vụ nào?
4. **Phân rã phụ thuộc:** bỏ một gói hoặc thành phần khỏi môi trường thử thì phần nào ngừng hoạt động? Chỉ thử gỡ nếu có quyền và môi trường riêng bảo đảm an toàn; có thể dùng cấu hình/manifest để đối chứng thay thế.
5. **Đối chiếu nguồn hỗ trợ:** nhà sản xuất có hỗ trợ đường mở rộng/API và phiên bản này không? Ai chịu trách nhiệm khi nâng cấp lỗi?
6. **Tái triển khai:** bộ phận triển khai khác có thể tái lập điều kiện từ bản xuất cấu hình, gói và hướng dẫn đã lưu không?
7. **Đo hậu quả:** nếu thay đổi rule, add-on hay code, test hồi quy nào cần chạy lại?

Một thao tác dùng “drag-and-drop” không tự chứng minh là C. Nếu nó sinh và thực thi script tùy biến theo logic riêng, cần xác định **chủ thể chịu trách nhiệm bảo trì logic đó**. Nếu ERP tự sinh cấu hình trên cơ chế hỗ trợ, có thể là C, với bằng chứng phù hợp.

### Trường hợp ranh giới

| Trường hợp | Cách xử lý phân loại |
|---|---|
| Tích hợp sẵn một nút bật tính năng | Có thể thuộc S nếu chỉ kích hoạt tính năng chuẩn; mô tả cài đặt bắt buộc |
| Workflow bằng giao diện rule builder | C nếu chỉ dùng công cụ cấu hình được hỗ trợ |
| Báo cáo từ công cụ báo cáo chuẩn, chọn trường/lọc | Thường C; cần xác định có viết logic riêng không |
| Báo cáo viết truy vấn SQL hoặc code tính toán riêng | X cho phần logic bespoke, dù chạy trong ERP |
| Module chính hãng phải mua license riêng | Xác minh là module chuẩn trong danh mục hay gói bổ sung độc lập; ghi license riêng |
| Plugin bên thứ ba cài từ marketplace | A, kèm version/SLA; nếu phải code riêng thêm thì A + X |
| Sửa source lõi của ERP | X, ghi rõ có được hỗ trợ hay không và chi phí nâng cấp |
| API chính hãng gọi bằng dịch vụ do khách hàng viết | API là khả năng chuẩn; **dịch vụ gọi và điều phối là X** |
| Thao tác Excel thủ công ngoài ERP để đạt kết quả | Ghi workaround thủ công và owner; không tô thành S/C/A/X của ERP |
| Nhà cung cấp hứa đưa chức năng vào phiên bản tương lai | UNVERIFIED tại phiên bản hiện tại; theo dõi roadmap/cam kết riêng |

Không có một cách đặt tên marketing đủ tin cậy để phân loại mọi sản phẩm. Mục tiêu của lab là **làm rõ điều kiện để giải pháp thực sự hoạt động và được hỗ trợ**.

## 11. Tách mức độ phù hợp nghiệp vụ khỏi mức độ rủi ro kỹ thuật

Khi mọi phương án đều PASS trong dữ liệu thử, chất lượng so sánh phụ thuộc vào việc đánh giá các hệ quả sau:

| Trục đánh giá | Câu hỏi | Dấu hiệu hoặc nguồn đo |
|---|---|---|
| Fit nghiệp vụ | Có đáp ứng đủ các biến thể bắt buộc, bao gồm ngoại lệ không? | Test case + bằng chứng được chủ nghiệp vụ xác nhận |
| Tính đúng số liệu | Có bảo toàn trạng thái, số lượng, giá trị và phê duyệt không? | Đối soát, log và oracle độc lập |
| Kiểm soát / SoD | Có chặn hành vi sai và lưu audit trail đúng không? | Negative tests, ma trận quyền |
| Rủi ro vận hành | Khi lỗi/trễ/trùng, ai giám sát và xử lý? | Runbook, hàng đợi, retry, log, SLA |
| Khả năng nâng cấp | Thay đổi version ERP, plugin hay API có cần sửa lớn không? | Hỗ trợ version, bản thử nâng cấp, hợp đồng |
| Tài sản và trách nhiệm | Ai sở hữu cấu hình, gói, mã nguồn và quyền sửa? | Hợp đồng, repository, license, tài liệu |
| Chi phí sở hữu | Phải trả gì một lần và định kỳ? | Phân rã license, triển khai, vận hành, nâng cấp |
| Khả năng bàn giao | Đội doanh nghiệp có thể tự vận hành và sửa lỗi theo quyền không? | Hướng dẫn, đào tạo, mức phụ thuộc đối tác |
| Khả năng mở rộng | Có thể tăng pháp nhân, lượng chứng từ, người dùng hoặc quy tắc không? | Thử tải, mô hình dữ liệu, giới hạn license |
| Khả năng quay lui | Nếu lỗi sau release, có rollback hoặc tắt thành phần an toàn không? | Chiến lược release, backup, test phục hồi |

Cần đánh giá **mức rủi ro theo tình huống cụ thể**. Một add-on có nhà cung cấp mạnh, API công khai và cam kết bảo trì có thể ít rủi ro hơn một script tự viết không có chủ sở hữu. Một tùy chỉnh nhỏ bằng extension API được hỗ trợ có thể an toàn hơn can thiệp trực tiếp cơ sở dữ liệu, dù cùng ký hiệu X.

### Không dùng tổng điểm để che lỗi điều kiện bắt buộc

Một biến thể liên quan đến SoD có thể được xác định là **mandatory gate**. Nếu tạo và tự duyệt PR vẫn có thể xảy ra trái quy định, điểm giao diện hoặc giá rẻ không làm biến thể đó “đạt”.

Quy trình hợp lý:

~~~text
Xác nhận các yêu cầu bắt buộc
               |
               v
      Chạy và kiểm chứng test
               |
               v
   Có đủ bằng chứng về pass gate?
      /                     \
    Không                    Có
     |                       |
Loại / chờ sửa,         Đánh giá chi phí,
thử lại hoặc            bảo trì, nâng cấp,
chấp nhận ngoại lệ      vận hành và rủi ro
đúng thẩm quyền               |
      \                     /
       v                   v
          Quyết định có căn cứ
~~~

Nếu một gate cho phép ngoại lệ, thẩm quyền, điều kiện bù trừ, thời hạn và bằng chứng ngoại lệ phải được quy định **trước khi** chấp thuận; không sửa tiêu chí vì kết quả bất lợi.

## 12. So sánh chi phí có cùng cơ sở

Trong ERP, chức năng chuẩn có thể nằm trong một license đắt, add-on có phí định kỳ, cấu hình cần nhiều công sức ban đầu và tùy chỉnh có chi phí hỗ trợ/nâng cấp. Vì vậy, **ít tùy chỉnh không đồng nghĩa rẻ nhất**.

Một công thức tổng quát trong kỳ đánh giá:

**TCO = chi phí license/subscription + cấu hình + add-on + phát triển riêng + tích hợp + chuyển đổi dữ liệu + kiểm thử + đào tạo + vận hành + hỗ trợ + nâng cấp + các chi phí khác theo phạm vi.**

Bảng ước tính minh họa cho **chính biến thể phê duyệt trong lab, kỳ ba năm**, đơn vị triệu VND:

| Khoản mục | SOL-A | SOL-B | Ghi chú |
|---|---:|---:|---|
| Phần license ERP phân bổ cho phạm vi lab trong 3 năm | 420 | 390 | Giả định phân bổ; không phải báo giá |
| Cấu hình và triển khai workflow | 70 | 65 | Công sức thiết lập và kiểm thử |
| Add-on và phí bảo trì tương ứng | 0 | 120 | SOL-A không dùng add-on trong bài lab |
| Tùy chỉnh ban đầu | 130 | 80 | SOL-A VAR-04; SOL-B VAR-06 |
| Bảo trì, regression và hỗ trợ riêng trong 3 năm | 90 | 100 | Ngoài phí add-on nếu không trùng |
| **Tổng giả định** | **710** | **755** | Chưa bao gồm các phạm vi ERP khác |

Cách kiểm tra:

- SOL-A = 420 + 70 + 0 + 130 + 90 = **710 triệu VND**.
- SOL-B = 390 + 65 + 120 + 80 + 100 = **755 triệu VND**.
- Chênh lệch trong giả định là **45 triệu VND**, tương đương SOL-B cao hơn khoảng 6,34% so với 710.

Các giá trị giả định **không đủ để quyết định lựa chọn ERP**. TCO thật phải xét phạm vi hệ thống toàn doanh nghiệp, số người dùng, tải, điều khoản gia hạn, thuế, lộ trình nâng cấp, chênh lệch năng lực và rủi ro hỗ trợ.

Đừng nhân **chi phí triển khai một lần** theo số năm hoặc tính **phí add-on đã bao gồm bảo trì** thêm một lần. Nếu nền tảng cần một add-on cho ba biến thể, không cộng ba lần phí license khi cùng một gói dùng chung.

### Độ nhạy cần xem trước khi khuyến nghị

- Nếu số công ty con tăng từ 2 lên 10, license/thiết kế quyền có tăng theo pháp nhân không?
- Nếu nâng cấp ERP sau hai năm, add-on và mã tùy chỉnh có được hỗ trợ trong phiên bản mới không?
- Nếu đối tác phát triển dừng hỗ trợ, ai có quyền và năng lực sửa logic?
- Nếu chính sách phê duyệt đổi mỗi quý, cấu hình có cần đội lập trình can thiệp không?
- Nếu quy trình phê duyệt truyền sang ngân hàng hoặc mua sắm ngoài ERP, chi phí tích hợp nào phát sinh?

Nên ghi giả định, nguồn giá, kỳ đánh giá và phần **chưa được tính** ngay cạnh bảng TCO.

## 13. Từ lab sang fit-gap: dùng nhãn phân loại như một đầu vào quyết định

Lab hỗ trợ chuyển một yêu cầu thành lựa chọn thiết kế có căn cứ:

| Kết quả lab | Đầu ra fit-gap có thể tạo | Bước kế tiếp |
|---|---|---|
| **S + PASS** | Fit bằng chức năng chuẩn trong điều kiện đã thử | Xác nhận yêu cầu, quyền, dữ liệu, hồi quy ở SIT/UAT |
| **C + PASS** | Fit thông qua cấu hình được hỗ trợ | Chốt blueprint, tham số, vai trò quản trị thay đổi |
| **A + PASS** | Fit thông qua ứng dụng bổ sung | Đánh giá license/SLA, an toàn thông tin, quyền gói, nâng cấp |
| **X + PASS** | Fit qua phát triển riêng | Lập design spec, owner, code review, unit/integration tests, chi phí |
| **Bất kỳ lớp + FAIL** | Gap hoặc phương án chưa đạt tiêu chí | Ghi nguyên nhân, phương án thay thế, quyết định xử lý |
| **UNVERIFIED/BLOCKED** | Chưa đủ bằng chứng kết luận | Bổ sung test/POC, owner, hạn và hệ quả nếu chưa chốt |

Kết quả một biến thể có thể tạo **yêu cầu cấu hình**, **danh mục gói**, **backlog phát triển** hoặc **quyết định chấp nhận thay đổi quy trình**. Không mặc nhiên biến mọi gap thành một customization ticket. Cần hỏi:

1. Yêu cầu có thật sự bắt buộc và có nguồn phê duyệt không?
2. Có cách sử dụng chức năng chuẩn hoặc thay đổi quy trình phù hợp mà vẫn giữ kiểm soát không?
3. Có cấu hình được hỗ trợ đáp ứng mà không cần code riêng không?
4. Nếu dùng add-on, điều khoản bảo trì, bảo mật và phiên bản đã rõ chưa?
5. Nếu phát triển riêng, có đường extension API được hỗ trợ không?
6. Nếu không phương án nào đạt, hậu quả với lựa chọn nền tảng và phạm vi là gì?

### Mô hình đường truy vết

~~~text
REQ-P2P-014  (quy tắc duyệt đa cấp và SoD)
      |
      v
VAR-01 ... VAR-07 (các biến thể cần xác minh)
      |
      v
TEST-VAR-xx -> RUN-A/B-xx -> EVIDENCE-xx
      |                     |
      |                     +--> S/C/A/X và phụ thuộc
      v
GAP-P2P-014 (fit-gap được xác nhận)
      |
      v
DEC-ERP-014 (quyết định phương án được duyệt)
      |
      +--> CFG-WF-014 (bản cấu hình)
      +--> PKG-APP-014 (nếu có add-on)
      +--> EXT-WF-014 (nếu có tùy chỉnh)
      |
      v
SIT-P2P-014 -> UAT-P2P-014 -> CUT-ERP-014
      |
      v
OPS-WF-014 (giám sát, hỗ trợ, hướng dẫn vận hành)
~~~

Đây là **mã ví dụ**. Điều quan trọng là có thể đi từ một quyết định triển khai về đúng **bằng chứng đã tạo ra nhận định fit-gap** và ngược lại.

## 14. Bằng chứng cần giao cho đội tích hợp, phân quyền và dữ liệu

Dù lab chọn chức năng chuẩn, cấu hình, add-on hay mã riêng, vẫn cần xác minh những phụ thuộc xuyên phòng ban.

### Tích hợp

Cần kiểm tra luồng dữ liệu và trách nhiệm hệ thống:

- Ai là nguồn tạo yêu cầu và ai là nguồn ghi quyết định phê duyệt?
- Có **transaction ID** hoặc khóa tương quan để chống trùng khi gửi lại sự kiện không?
- Khi một hệ thống lỗi, trạng thái hai bên có cách đối soát và khôi phục không?
- Khi cập nhật sau phê duyệt, bản tin hủy hiệu lực phê duyệt cũ có được gửi chính xác không?
- Add-on hoặc code riêng có gọi API được hỗ trợ, quản lý lỗi và log đúng không?

**Ví dụ mở rộng:** Nếu SOL-B dùng add-on ký duyệt nhưng trạng thái chấp thuận phải trả về ERP qua một dịch vụ tự viết, hồ sơ phải ghi **A + X** cho phần liên quan, dù giao diện cuối của người dùng chỉ thấy một nút duyệt.

### Phân quyền và kiểm soát

Cần đối chiếu:

- Vai trò tạo, sửa, duyệt, cấp quyền, ủy quyền và xem lịch sử.
- Tách nhiệm vụ giữa người lập và người duyệt, kể cả người dùng có nhiều vai trò.
- Phân cách pháp nhân/kho/đơn vị và quyền quản trị hệ thống.
- Tài khoản tích hợp hoặc add-on có được cấp quyền **tối thiểu cần thiết** không?
- Audit trail có ghi đúng người làm, người duyệt thay, giá trị và phiên bản chứng từ không?

Một tiện ích workflow “đẹp” nhưng cấp tài khoản dịch vụ quyền ghi mọi công ty có thể tạo rủi ro cao không lộ ra ở demo thông thường.

### Chuyển đổi và đối soát dữ liệu

Cần xác định điều gì sẽ được chuyển sang ERP mới:

- Trạng thái yêu cầu/đơn mua đang mở.
- Thông tin người duyệt, thời hạn ủy quyền và lịch sử phê duyệt liên quan.
- Mã pháp nhân, người dùng, phòng ban, hạn mức và mã danh mục.
- Những bản ghi bị từ chối, hủy hoặc đang chờ được xử lý.
- Cách đối chiếu số lượng/trạng thái giữa hệ cũ và hệ mới tại ngày chốt.

Nếu add-on mới quản lý riêng lịch sử duyệt, hồ sơ migration phải mô tả **chủ hệ thống của lịch sử đó và cách truy xuất sau go-live**. Nếu dịch vụ tùy chỉnh chỉ trả trạng thái cuối mà làm mất người duyệt và thời điểm, phải đánh giá khả năng đáp ứng mục tiêu kiểm toán.

## 15. Kiểm thử tiếp sau lab: không dùng PASS lab thay cho SIT và UAT

Một biến thể có thể PASS với 5 chứng từ trong sandbox nhưng lỗi khi có hàng nghìn giao dịch, thay đổi quy tắc trong lúc vận hành hoặc nâng cấp ERP.

| Giai đoạn | Mục tiêu | Nội dung phải kế thừa từ lab |
|---|---|---|
| Fit-gap / solution blueprint | Chọn phương án và ghi phụ thuộc | Nhãn S/C/A/X, giới hạn, chi phí, quyết định |
| Thiết kế chi tiết | Biến phương án thành cấu hình/gói/mã được quản lý | Bản xuất rule, package version, code owner |
| SIT | Kiểm tra liên thông, lỗi, retry, dữ liệu và hồi quy | Kịch bản biến thể, negative tests, log, integration |
| UAT | Nghiệp vụ xác nhận theo vai trò và trường hợp thực tế | Giá trị biên, quyền, ủy quyền, kiểm soát sau sửa |
| Nonfunctional tests | Xác minh tải, bảo mật, phục hồi và giám sát | Điều kiện công suất, API, account và SLA cần đo |
| Migration rehearsal | Đối soát hồ sơ/trạng thái/luồng đang mở | Dữ liệu chuẩn, audit history và nguồn chủ |
| Cutover | Duy trì workflow và quyền khi chuyển hệ thống | Thứ tự cài gói, cấu hình, migrate, kích hoạt và rollback |
| Hypercare | Theo dõi lỗi đầu chu kỳ và bàn giao | Runbook, phân cấp xử lý nhà sản xuất/add-on/custom |

### Kịch bản hồi quy bắt buộc khi thay đổi lớp giải pháp

Nếu chỉnh sửa quy tắc duyệt, thay package hoặc sửa handler tùy chỉnh, ít nhất cần đánh giá lại:

- Ngưỡng biên (20 và 100 triệu theo chính sách giả định).
- Quyền tự duyệt và quyền giữa các pháp nhân.
- Ủy quyền trước/trong/sau thời gian hiệu lực.
- Thay đổi số tiền sau duyệt và hủy hiệu lực cũ.
- Sự kiện đến lặp hoặc bị trễ nếu có tích hợp.
- Dữ liệu và trạng thái của chứng từ đang chờ giữa lúc cập nhật.
- Khả năng xem audit trail trên môi trường/hệ thống vận hành mục tiêu.

Phạm vi regression thực tế do mức tác động thay đổi quyết định. Không mặc định chỉ vì một add-on phát hành bản vá nhỏ mà không ảnh hưởng workflow hoặc API.

## 16. Những lỗi thường gặp khi đọc kết quả thử nghiệm

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| “Demo thấy được” nên đánh dấu S + PASS | Lẫn khả năng quảng bá với bằng chứng triển khai | Thu baseline, thành phần đã cài, script/config và RUN ID |
| Mọi thứ cài qua marketplace đều là chuẩn | Bỏ sót giấy phép, hỗ trợ và rủi ro nâng cấp | Ghi package, hãng cung cấp, phiên bản và hợp đồng |
| Coi low-code là luôn không tùy chỉnh | Không có owner cho logic nghiệp vụ riêng | Xác định có script/handler bespoke hay chỉ config hỗ trợ |
| Ghi một nhãn duy nhất cho luồng nhiều lớp | Mất phụ thuộc add-on và code nối | Ghi S/C/A/X kết hợp và mô tả từng thành phần |
| Chỉ thử luồng thuận | Bỏ qua lỗi quyền, biến thể biên và sửa sau duyệt | Thử âm tính, ngưỡng và ngoại lệ |
| Cho rằng PASS nghĩa là đã sẵn sàng sản xuất | Thiếu tải, đối soát, vận hành và migration | Kế thừa kịch bản sang SIT/UAT/cutover |
| Thay điều kiện test sau khi xem kết quả | Thiên lệch so sánh các nền tảng | Baseline tiêu chí trước test; thay đổi có phê duyệt |
| Gộp kết quả nhiều phiên bản sản phẩm | Không tái hiện được | Lưu đúng ERP/add-on/custom release từng RUN |
| Thất bại rồi xếp loại “unsupported” ngay | Có thể do môi trường, dữ liệu, quyền hoặc sai cấu hình | Phân tích defect, thử lại có kiểm soát |
| Thấy có API là coi tích hợp chuẩn | Bỏ qua dịch vụ, mapping và error handling cần code | Phân loại riêng thành phần tích hợp |
| Chấm X thấp trong mọi trường hợp | Mất đánh giá thực tế về fit và giá trị khác biệt | Chấm theo tiêu chí thực, rủi ro và TCO |
| Không lưu nguồn của chi phí | Quyết định dựa trên ước tính thiếu phạm vi | Ghi báo giá/giả định, kỳ và phần chưa tính |
| Không kiểm tra quyền của add-on | Có nguy cơ truy cập chéo đơn vị | Test quyền, service accounts, audit và SoD |

## 17. Mẫu phiếu kết quả lab cho từng biến thể

Dùng mẫu sau để tránh một bảng kết quả quá ngắn:

~~~yaml
runId: "RUN-SOL-A-VAR-04-01"
labId: "LAB-ERP-P2P-009"
requirementId: "REQ-P2P-014"
variantId: "VAR-04"
testId: "TEST-VAR-04"
solutionId: "SOL-A"
productVersion: "version/build đã chạy"
testEnvironment: "SANDBOX-ERP-A"
testDataId: "DATA-P2P-V1"
testDate: "YYYY-MM-DD"
expectedOutcome: "Đổi 75 lên 125 triệu phải duyệt lại ba cấp"
actualOutcome: "Mô tả số liệu và log thực tế"
status: "PASS" # hoặc FAIL/BLOCKED/NOT_RUN/UNVERIFIED
deliveryMechanism:
  layers: ["S", "C", "X"]
  standardFunction: "PR và audit cơ bản"
  configurationRef: "CFG-WF-V2"
  addOnRef: null
  customReleaseRef: "EXT-WF-X1"
  externalIntegrationRef: null
evidence:
  - "Bản ghi chứng từ trước/sau"
  - "Workflow history"
  - "Log chặn phát PO từ phê duyệt cũ"
  - "Bản phát hành và bằng chứng triển khai handler"
validation:
  businessOwner: "Vai trò xác nhận nghiệp vụ"
  technicalOwner: "Vai trò xác nhận cơ chế triển khai"
  controlOwner: "Vai trò xác nhận kiểm soát quyền"
limitations:
  - "Chưa kiểm thử số lượng người dùng lớn"
  - "Chưa kiểm chứng trên phiên bản ERP mục tiêu sau nâng cấp"
followUp:
  - "SIT cho giao dịch đến trễ và retry"
  - "UAT cho trường hợp ủy quyền"
~~~

Mẫu YAML trên là **hình thức minh họa ghi nhận**, không phải schema bắt buộc hay kết quả thực tế. Các ID, bản phiên, đường dẫn bằng chứng và vai trò phải được thay bằng dữ liệu đúng trong dự án.

### Những phần không được để mơ hồ

- Trường **actualOutcome** cần ghi kết quả quan sát cụ thể, không chỉ “OK”.
- Trường **status** phải tương ứng với tiêu chí đã chốt.
- Trường **deliveryMechanism.layers** chỉ được ghi sau khi xác minh thành phần thực tế.
- Trường **limitations** giúp người quyết định hiểu điều gì **chưa** được chứng minh.
- Trường **validation** ghi đúng chủ thể đã xác nhận, không gán quyền phê duyệt thay người khác.

## 18. Bài tập thực hành có hướng dẫn tự đối chiếu

### Đề bài: phân loại từng biến thể của luồng chuyển dữ liệu kho

Một doanh nghiệp giả định đang so sánh hai ERP để xử lý yêu cầu xuất vật tư sản xuất, nhận dữ liệu WMS và nhập thành phẩm sau kiểm tra. Những yêu cầu nghiệp vụ sau **đã được chốt trước khi thử**:

- **REQ-01:** Chỉ cấp phát vật tư ở trạng thái được phép sử dụng.
- **REQ-02:** Khi WMS gửi lại cùng một sự kiện xuất, ERP không trừ tồn lần thứ hai.
- **REQ-03:** Sau kiểm tra chất lượng, thành phẩm chưa đạt chỉ được nhập vùng cách ly, không nằm trong tồn có thể bán.
- **REQ-04:** Nhật ký tích hợp phải tra được lỗi và cho phép xử lý lại có kiểm soát.
- **REQ-05:** Người dùng kho Alpha không được sửa tồn kho Beta khi không có quyền.

Kết quả quan sát trong lab giả định:

| VAR | Mô tả kết quả và điều kiện cần có |
|---|---|
| VAR-W01 | Ngăn xuất lô bị giữ chất lượng bằng trạng thái kho có sẵn trong ERP chuẩn; thử âm tính đạt. |
| VAR-W02 | Chống xuất trùng chỉ đạt khi bật và thiết lập khóa giao dịch trong rule builder chính thức; retry đã thử thành công. |
| VAR-W03 | Trạng thái nhập chất lượng được xử lý bằng tiện ích quản lý lô của bên thứ ba, gói đã cài và cấp giấy phép; bài thử đạt. |
| VAR-W04 | Nhật ký sự kiện cần một dịch vụ tự viết nhận webhook và đẩy lỗi vào dashboard riêng; bài thử thành công. |
| VAR-W05 | Phân quyền sửa tồn theo pháp nhân đạt bằng ma trận vai trò chuẩn sau khi người quản trị cấu hình; thử truy cập chéo bị chặn. |
| VAR-W06 | Nhà cung cấp hứa phiên bản sắp tới tự đối soát tồn WMS/ERP; chưa có môi trường hoặc log để kiểm chứng. |

**Yêu cầu người học:**

1. Với mỗi biến thể, xác định **S, C, A, X hoặc kết hợp** và trạng thái PASS/FAIL/BLOCKED/UNVERIFIED phù hợp.
2. Nêu **bằng chứng phải lưu** để người khác tái hiện kết quả.
3. Chỉ ra **ai chịu trách nhiệm hỗ trợ** từng lớp, rủi ro khi nâng cấp và cách xử lý nếu thành phần phụ thuộc ngừng hoạt động.
4. Tạo ít nhất hai kịch bản SIT/UAT âm tính dựa trên các yêu cầu trên.
5. Xác định VAR nào **chưa đủ cơ sở** đưa vào quyết định lựa chọn ERP, và cần hành động tiếp theo gì.

### Gợi ý tự đối chiếu

| Biến thể | Cơ chế đáp ứng minh họa | Trạng thái | Lý do |
|---|---|---|---|
| VAR-W01 | **S** | PASS | Chức năng chuẩn đã được chạy và chặn đúng lô |
| VAR-W02 | **C** | PASS | Rule builder chính thức cần cấu hình; không phải code bespoke |
| VAR-W03 | **A**, có thể thêm C nếu phải cấu hình gói | PASS | Gói bên thứ ba đã chạy và có bản quyền/phiên bản riêng |
| VAR-W04 | **X**, trên nền API/webhook có thể thuộc S | PASS | Dịch vụ nghiệp vụ do dự án phát triển riêng |
| VAR-W05 | **S + C** hoặc C là cơ chế chính | PASS | Cơ chế quyền chuẩn cần khai báo ma trận theo pháp nhân |
| VAR-W06 | **Chưa đủ bằng chứng để xác định** | UNVERIFIED | Cam kết roadmap chưa là tính năng đã chạy |

Lưu ý: Với VAR-W01, nhãn S dựa trên giả định chức năng đã có và được hỗ trợ trong baseline. Với VAR-W05, ghi cả khả năng chuẩn và cấu hình có thể chính xác hơn chỉ ghi S; **quan trọng là mô tả được phần nào có sẵn và phần nào phải thiết lập**.

Bằng chứng tối thiểu nên gồm:

- Phiên bản ERP, gói và môi trường.
- Test ID, data ID, bản chụp/cấu hình hoặc mã phát hành cần thiết.
- Dấu vết tồn kho trước/sau, trạng thái lô, log chống trùng.
- Kết quả từ chối thao tác trái quyền, cùng dấu vết audit.
- Người xác nhận nghiệp vụ, người xác nhận kỹ thuật, phần hạn chế.

Các kịch bản âm tính hợp lý: thử xuất lô QC hold, gửi cùng transaction ID nhiều lần, thử nhân viên kho Alpha sửa tồn Beta, hoặc thử bán thành phẩm khi trạng thái quality hold. VAR-W06 cần có bản phát hành tương thích, thử nghiệm thực và dữ liệu đối soát trước khi có thể kết luận PASS.

## 19. Checklist kết thúc lab và bàn giao

Trước khi gửi đề xuất lựa chọn hoặc fit-gap, rà soát lần cuối:

- [ ] Mỗi biến thể có **yêu cầu gốc, dữ liệu đầu vào, điều kiện thử và kết quả mong đợi**.
- [ ] Các ứng viên chạy trong phạm vi tương đương; khác biệt môi trường được công bố.
- [ ] Mỗi kết quả có **RUN ID** và tài liệu/log có thể truy xuất.
- [ ] PASS/FAIL/UNVERIFIED được quyết định theo tiêu chí đã xác nhận.
- [ ] Mỗi biến thể ghi đầy đủ các **lớp S/C/A/X** thực sự cần thiết.
- [ ] Có bản phiên và quyền sử dụng của module, add-on, script và bản cấu hình.
- [ ] Những workaround thủ công và cam kết sản phẩm tương lai được ghi riêng.
- [ ] Các trường hợp biên, âm tính, phân quyền, lỗi tích hợp và đối soát quan trọng đã được thử.
- [ ] Tổng chi phí và rủi ro vận hành/nâng cấp được đánh giá với giả định có nguồn.
- [ ] Chủ nghiệp vụ, kỹ thuật và kiểm soát đã xác nhận phần thuộc thẩm quyền.
- [ ] Kết quả chưa chắc chắn có owner, thời hạn và điều kiện thử bổ sung.
- [ ] Hồ sơ chuyển tiếp sang thiết kế, SIT/UAT, migration, cutover và hypercare có liên kết truy vết.

## 20. Ghi nhớ

Trong lab so sánh nền tảng ERP, **“có thể làm được”** và **“làm được bằng cơ chế nào”** là hai thông tin phải được chứng minh riêng. **Chức năng chuẩn (S)**, **cấu hình (C)**, **ứng dụng bổ sung (A)** và **tùy chỉnh (X)** là các lớp cung cấp giải pháp; chúng có thể cùng xuất hiện trong một biến thể và không tự tạo ra thứ hạng chất lượng.

Một kết quả đối chứng đáng tin cần kết hợp **kịch bản rõ ràng, tiêu chí đo trước, bằng chứng chạy thật, danh sách phụ thuộc, quyền và kiểm soát, chi phí/rủi ro vòng đời, cùng khả năng truy vết đến quyết định và kiểm thử triển khai**. Làm được điều đó giúp tổ chức lựa chọn ERP có căn cứ, hạn chế bất ngờ khi tích hợp, phân quyền, di chuyển dữ liệu, nghiệm thu và hỗ trợ vận hành.
