# Xác định phạm vi kho BW/4HANA trong hệ thống hiện có

> **Trọng tâm bài học:** Xác định ranh giới BW/4HANA theo sản phẩm dữ liệu, namespace chứng từ, điểm lưu và đường tiêu thụ có bằng chứng, thay vì khoanh vùng bằng tên công cụ. **Nguyên tắc cốt lõi:** Chỉ kết luận đạt khi cùng phạm vi, grain, mốc nguồn và audience đã được đối chiếu bằng khóa cùng payload; tổng tiền khớp hoặc nhãn live không thay thế các điều kiện đó.

## Mục tiêu học tập

- Phân biệt đối tượng persist, đối tượng ảo và bản copy ở consumer trong một đường dữ liệu BW/4HANA.
- Lập inventory nối sản phẩm báo cáo với nguồn, quy tắc, phiên bản, cut, audience và owner của từng ranh giới.
- Xác định grain dòng chứng từ và bộ khóa có namespace để không gộp nhầm hai nguồn có cùng mã công ty.
- Tính count, số khóa thiếu/trùng, sai payload và tổng theo currency để phát hiện bộ dữ liệu có tổng đúng nhưng thiếu phạm vi.
- Đánh giá riêng dữ liệu đã chốt, nhánh current, route live và model import mà không suy rộng kết quả của đường này sang đường khác.
- Hoàn thiện biên bản phạm vi có điều kiện HOLD, bằng chứng còn thiếu, người chịu trách nhiệm và tiêu chí mở lại phạm vi.

Một sơ đồ có ô SAP S/4HANA, ô BW/4HANA và ô báo cáo chưa trả lời được câu hỏi quan trọng: **BW chịu trách nhiệm cho dữ liệu nào, ở mốc nào, qua quy tắc nào và tới đâu thì bàn giao cho người khác?** Một báo cáo dùng kết nối live tới BW vẫn có thể đọc bộ dữ liệu BW được nạp từ nguồn cách đó nhiều giờ. Ngược lại, một đối tượng nằm trong mô hình BW có thể chỉ mô tả cách đọc dữ liệu bên ngoài, không giữ bản sao giao dịch của riêng nó.

Bài thuộc chương **Kiến trúc BW/4HANA** của **SAP_DATA_ANALYTICS**. Mục đích là đặt đúng phạm vi kho hiện có trước khi bổ sung trích xuất, ADSO, CompositeProvider hoặc Query. Trọng tâm xuyên suốt module vẫn là đi từ chứng từ nguồn tới sản phẩm dữ liệu, giữ quy tắc nghiệp vụ, phân quyền và khả năng đối chiếu. Bài không phải dự án chuyển đổi toàn bộ landscape, hướng dẫn cài đặt BW hay cam kết thay BW bằng Datasphere.

Đầu ra cần làm được là một **hồ sơ ranh giới có thể kiểm chứng**: danh mục đường dữ liệu, phạm vi nghiệp vụ, nơi lưu bản sao, nơi tính chỉ tiêu, người chịu trách nhiệm và điều kiện nghiệm thu. Người học phải giải thích được vì sao hai tổng tiền bằng nhau vẫn chưa cho phép ký đúng kiến trúc hoặc đúng dữ liệu.

**Ranh giới thực hành:** Tất cả mã hệ thống, object, persona, thời điểm và số tiền trong tình huống dưới đây đều tổng hợp. JavaScript chỉ xử lý mảng trong bộ nhớ; không kết nối SAP, không gọi API, không mở database, không tạo hoặc chạy process chain, không thay cấu hình và không ghi dữ liệu nghiệp vụ. Các bước thu thập bằng chứng là thiết kế bàn giao cho người có quyền, không phải ghi nhận đã khảo sát một hệ thống thật.

## 1. Phạm vi kho là một hợp đồng, không phải một danh sách công nghệ

### 1.1 Bắt đầu từ câu hỏi mà kho phải trả lời

Giả sử phòng kiểm soát cần xem các dòng phát sinh thực tế đã ghi sổ của tháng 11, từ hai hệ thống nguồn, theo từng công ty và đồng tiền chứng từ. Người kiểm phải truy về được dòng gốc và nhận ra khoản điều chỉnh hoặc chứng từ đảo. Đó là yêu cầu khác với xem hóa đơn mới nhất, theo dõi đơn hàng chưa giao hoặc tính kế hoạch doanh thu năm tới.

Viết câu hợp đồng trước khi vẽ lớp kỹ thuật:

> Kho phục vụ phân tích các dòng nhật ký thực tế trong phạm vi hệ thống, client, sổ, công ty, năm và kỳ đã chốt; giữ grain dòng chứng từ, số tiền có dấu và currency nguồn; chỉ công bố một mốc dữ liệu khi đã đối chiếu đầy đủ tới mốc đó và xác nhận đường tiêu thụ đúng audience.

Trong câu này, “thực tế” không có nghĩa mọi dữ liệu trên ERP. “Tháng 11” không tự quyết định dùng ngày hóa đơn hay ngày hạch toán. “Đã ghi sổ” không phải tên một cờ mặc định được phép đoán từ mọi CDS. Mỗi điều kiện cần được chủ dữ liệu giải thích cho đúng object nguồn.

Một phạm vi rõ gồm ít nhất bốn mặt:

| Mặt phạm vi | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Nghiệp vụ | Cái gì được tính, cái gì không? | Dòng thực tế đã ghi sổ; không tính kế hoạch hoặc đơn hàng mở |
| Dữ liệu | Định danh, thời gian, tiền tệ và độ chi tiết là gì? | Bảy trường khóa; ngày hạch toán; giữ nguyên signed minor và currency |
| Dịch vụ | Người dùng cần lúc nào, có cần tái lập ảnh cũ không? | Đối chiếu tại cutoff 18:00; bản công bố gắn manifest riêng |
| Trách nhiệm | Ai cung cấp, biến đổi, xác nhận và vận hành? | Chủ nguồn, chủ kho, chủ Query, chủ báo cáo và người phê duyệt |

Dùng tên object để thay bốn mặt này thường dẫn tới lỗi rất thực tế: nhóm BW nói đã có Query, nhóm báo cáo nói màn hình đã refresh, nhưng không ai chứng minh dữ liệu đã đủ cho cùng một mốc nguồn.

### 1.2 Tách bốn loại “đang có”

Khi khảo sát hệ thống hiện có, không gộp các khẳng định sau:

1. **Có thiết kế:** Có định nghĩa object hoặc sơ đồ được lưu.
2. **Có runtime phù hợp:** Định nghĩa đang được dùng đúng với phiên bản đã duyệt.
3. **Có dữ liệu đạt hợp đồng:** Tập đọc lại đúng ảnh, đầy đủ khóa và payload.
4. **Có dịch vụ được phép dùng:** Consumer có đúng capability, identity, phạm vi dữ liệu và điều kiện vận hành.

Một object tồn tại không chứng minh có dòng dữ liệu. Một request hoàn tất không chứng minh Query đang đọc đúng tập đó. Query đúng với người kiểm cũng không chứng minh đúng với người dùng cuối. Ngược lại, một object ít được dùng chưa phải đối tượng có thể xóa: nó có thể giữ bằng chứng, làm đầu vào cho quy trình khác hoặc phục vụ tái lập dữ liệu.

Kết luận khảo sát nên dùng các nhãn có nghĩa rõ trong hồ sơ, chẳng hạn `CONFIRMED`, `UNVERIFIED`, `OUT_OF_SCOPE` và `HOLD`. Đây là nhãn quản lý bằng chứng của bài, không phải trạng thái runtime SAP. Không đổi `UNVERIFIED` thành “không có” chỉ vì người khảo sát không được phép nhìn object.

### 1.3 Những gì không được tự đưa vào nhiệm vụ

“Xác định phạm vi” không tự cho phép:

- Bật extractor, lấy thêm dữ liệu sản xuất hoặc tăng tải đọc nguồn.
- Đổi khóa, xóa request, kích hoạt lại ADSO hay sửa Query để số khớp.
- Mở quyền tạm hoặc dùng tài khoản quản trị thay persona người xem.
- Chuyển route báo cáo từ BW Query sang SQL view rồi coi là cùng dịch vụ.
- Tắt luồng cũ, thay lịch nạp, migrate object hay công bố kho mới.

Một đề xuất kiến trúc có thể ghi các công việc đó là hạng mục cần người có thẩm quyền xem xét. Hồ sơ khảo sát không phải giấy phép thực hiện chúng.

## 2. Đọc các lớp BW/4HANA mà không nhầm với từng bản sao dữ liệu

### 2.1 Khung chức năng cần nhận diện

SAP mô tả BW/4HANA như một bộ công cụ cho thu nhận, lưu trữ, mô hình hóa và phân tích dữ liệu kho; việc vận hành còn liên quan lịch nạp, giám sát và bảo vệ truy cập. Khi khảo sát, vì vậy phải nhìn cả luồng dữ liệu lẫn dịch vụ vận hành, thay vì chỉ kiểm database đang chạy. [SAP Learning: Describing How SAP BW/4HANA Supports Data Warehousing](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/describing-how-sap-bw-4hana-supports-data-warehousing_f641e3d4-4c02-40f8-a56e-8080a2371567).

Với một sản phẩm cụ thể, có thể đặt năm câu hỏi kiến trúc sau:

| Ranh giới | Điều cần làm rõ trong hồ sơ | Sai lầm thường gặp |
|---|---|---|
| Nguồn → thu nhận | Object nào, fields nào, scope nào, cơ chế đọc nào được phép? | Thấy connection hợp lệ là nhận mọi CDS đều dùng được |
| Thu nhận → dữ liệu kho | Cái gì được giữ raw, cái gì được chuẩn hóa, khóa/mode cập nhật ra sao? | Cộng tất cả record kỹ thuật như giao dịch mới |
| Dữ liệu kho → mô hình dùng chung | Nguồn nào được union/join, có trùng phạm vi không? | Cùng tên company nên coi cùng namespace |
| Mô hình → BW Query | Filter, biến, quy tắc tổng hợp và đơn vị nào có hiệu lực? | Query chỉ là đổi tên các cột |
| Query → consumer | Route, identity, phiên bản, coverage và số đang thấy là gì? | Refresh màn hình đồng nghĩa dữ liệu nguồn mới nhất |

Đây là khung đọc một đường sản phẩm, không bắt buộc mỗi hàng phải có một object hoặc một lần persist riêng. Một phép chuẩn hóa có thể được thực hiện ở thời điểm nạp hoặc ở tầng đọc, nhưng phải biết **đang xảy ra ở đâu** và ảnh hưởng sản phẩm nào.

### 2.2 Phân biệt object lưu dữ liệu và object ảo

Trong tài liệu SAP, InfoProvider có thể là loại lưu dữ liệu hoặc loại tập hợp dữ liệu ở thời điểm truy vấn. ADSO và Characteristic InfoObject có vai trò lưu trữ phù hợp với loại dữ liệu của chúng; CompositeProvider và Open ODS View thuộc nhóm ảo. CompositeProvider kết hợp nguồn nhưng không trở thành một kho lưu giao dịch thứ hai chỉ vì có tên riêng. [SAP Learning: Describing InfoProviders](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/describing-infoproviders_d2a8fc08-15d3-4a64-bf9b-02edf06e0398).

Cách ghi inventory cho tình huống học tập:

| Loại đối tượng | Vai trò cần xác nhận | Câu không nên viết chỉ từ tên loại |
|---|---|---|
| Source system / DataSource | Kết nối và mô tả phần dữ liệu được cung cấp; nguồn, object, schema và scope liên quan | “Có DataSource nên đã có đủ bản sao nguồn” |
| Transformation / DTP | Quy tắc biến đổi và đường chuyển dữ liệu cụ thể | “Có DTP là delta tự đúng cho mọi nguồn” |
| DataStore Object (advanced), gọi tắt ADSO | Nơi persist giao dịch theo modeling properties đã chọn | “ADSO nào cũng đọc cùng một trạng thái nội bộ” |
| Characteristic InfoObject | Định danh, thuộc tính, text hoặc hierarchy theo thiết kế master data | “Cùng mã hiển thị thì chắc chắn cùng thành viên” |
| Open ODS View | Mô tả truy cập và semantics cho nguồn được hỗ trợ | “Có Open ODS View thì dữ liệu không nằm trên bất kỳ storage nào” |
| CompositeProvider | Kết hợp các nguồn bằng logic đã định nghĩa | “Union tự biết loại phần dữ liệu chồng nhau” |
| BW Query | Hợp đồng phân tích trên InfoProvider và các yếu tố truy vấn | “Mọi đường đọc dưới Query đều có cùng ngữ nghĩa” |
| Process chain | Điều phối những quá trình được cấu hình | “Chain xanh là số liệu đã nghiệm thu” |

Trong hàng Open ODS View, “ảo” nói về bản thân đối tượng mô hình. Dữ liệu bên dưới có thể đã nằm ở một bảng hay một storage khác. Nếu bảng đó là replica thì đường truy cập ảo vẫn đọc một bản sao; nó không bỗng trở thành giao dịch nguồn tức thời. Muốn kết luận cần biết loại nguồn được hỗ trợ và chuỗi phụ thuộc cụ thể. [SAP Help: Supported Sources for Open ODS Views](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/aa957ea91b6143e6a9294b84d05456bc.html).

### 2.3 Không suy hành vi ADSO từ một nhãn lớp

ADSO có các modeling properties phục vụ những cách sử dụng khác nhau. Việc dùng inbound, active data và change log phụ thuộc cấu hình; không nên lấy số record ở một bảng kỹ thuật bất kỳ làm số dòng Query phải trả. Ở bước xác định phạm vi, chỉ ghi loại và thuộc tính đã được cung cấp bằng chứng, cùng tập dữ liệu nào được consumer đọc. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb).

Ví dụ, hai bộ 10 dòng ở lớp tiếp nhận và lớp đã chuẩn hóa có thể cùng biểu diễn một tập 10 dòng nghiệp vụ. Cộng thành 20 là đếm số lần lưu, không phải số giao dịch. Ngược lại, một record kỹ thuật bị xử lý lại có thể tạo nhiều dấu vết request mà không được phép tạo thêm giao dịch current. Câu hỏi đúng là: grain của tập đang đếm là receipt, request record, business key, ảnh lịch sử hay kết quả báo cáo?

Bài không hướng dẫn đọc trực tiếp các bảng nội bộ để thay route được hỗ trợ. Inventory phải nêu nơi cung cấp readback được phép và semantics của readback đó. Nếu chưa biết bộ phận nào xác nhận được, ghi owner cần bổ sung, không tự chọn một bảng vì thấy nó có nhiều dòng nhất.

### 2.4 LSA++ là nguyên tắc phân vai, không phải lý do nhân bản vô hạn

LSA++ giúp tổ chức dịch vụ và lớp có thể tái sử dụng, đồng thời cho phép phối hợp persistence với mô hình ảo. Khi đánh giá kho có sẵn, dùng khung này để hỏi mỗi lớp tạo giá trị gì và tách trách nhiệm ra sao. Không áp lại nguyên xi sơ đồ BW cũ, coi PSA/InfoCube/MultiProvider là danh sách object phải tạo mới trong BW/4HANA. [SAP Learning: Introducing the Enhanced Layered Scalable Architecture](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/introducing-the-enhanced-layered-scalable-architecture-lsa-_b2b6a2df-262c-459e-af01-a2b5d2238f51).

Một lớp persist có thể có lý do riêng trong dự án: tách tải nguồn khỏi giờ báo cáo, lưu ảnh đã chốt hoặc làm điểm tái xử lý. Tuy nhiên, ba mục đích đó phải được chứng minh bằng thiết kế retention, cập nhật và phục hồi; sự tồn tại của một ADSO không tự bảo đảm có lịch sử đầy đủ. Nếu đã overwrite ảnh cũ hoặc housekeeping đã xóa bằng chứng cần thiết, không thể viết “kho có corporate memory” như một bảo đảm tái lập mọi quá khứ.

Để tránh layer chỉ có tên, hỏi với mỗi điểm persist:

1. Đầu vào và grain được giữ là gì?
2. Nó khác gì dữ liệu ở lớp trước?
3. Ai cần đọc nó và trong điều kiện nào?
4. Chính sách cập nhật, retention và khôi phục có bằng chứng nào?
5. Nếu bỏ lớp này, mất khả năng cụ thể nào; nếu giữ, thêm chi phí và trách nhiệm nào?

Câu trả lời ở bước này là bằng chứng hoặc giả định cần xác minh, không phải quyết định xóa lớp.

## 3. Lập inventory theo đường dữ liệu được tiêu thụ

### 3.1 Đi từ sản phẩm về nguồn rồi kiểm chiều ngược lại

Trong khảo sát được phép, bắt đầu từ một báo cáo thực sự nằm trong phạm vi. Ghi technical ID của báo cáo và Query, không chỉ tên trên màn hình. Theo dependency trở lại mô hình, các điểm persist, nguồn và quy tắc liên quan. Sau đó đi xuôi từ nguồn đến báo cáo để hỏi có đường nào bị thiếu, rẽ nhánh hoặc dùng chung ngoài nhiệm vụ không.

Hai chiều không thay thế nhau:

- Đi ngược giúp tìm những gì đang đóng góp cho một sản phẩm.
- Đi xuôi giúp nhận ra một object nguồn hoặc lớp dùng chung có thêm consumer, nên không được tùy ý thay đổi cho riêng báo cáo này.

Nếu chỉ có sơ đồ thiết kế, gắn nhãn `DESIGN_EVIDENCE`. Muốn nói đường nào đang phục vụ phải liên kết thêm bản runtime và quan sát đúng thời điểm. Không suy production từ object trong môi trường thử nghiệm có cùng technical name.

### 3.2 Bộ cột inventory tối thiểu

| Cột | Ý nghĩa cần ghi | Ví dụ tổng hợp |
|---|---|---|
| Environment / release | Hệ thống và phiên bản nơi định nghĩa có hiệu lực | TRAIN_BW; release thực tế chưa xác minh |
| Technical ID + type | Định danh, không chỉ nhãn hiển thị | `ZL_FIN_CP`, CompositeProvider giả định |
| Business purpose | Vai trò đối với sản phẩm | Kết hợp dòng tài chính hai namespace |
| Upstream / downstream | Dependency và loại cạnh | Đọc `ZL_FIN_CORE`; cấp cho `ZL_FIN_Q` |
| Persistence | Bản thân object có giữ dữ liệu hay không | CP: không; nguồn phía dưới có persist |
| Grain / key | Một dòng đại diện cho gì | Dòng current tại S0; bảy thành phần khóa |
| Filters / rules | Những quy tắc ảnh hưởng population hoặc số | Ledger 0L, tháng 11, dấu nguồn giữ nguyên |
| Data cut / version | Mốc chứng minh được của dữ liệu, không phải giờ UI | S0, cutoff nguồn 18:00 theo manifest |
| Audience / route | Ai xem qua đường nào | U_ALL qua BW Query; chưa có runtime |
| Owner / evidence | Người xác nhận và phần còn thiếu | Chủ kho; readback P0 đang thiếu hai khóa |

Không bắt buộc nhét secrets, connection string, host thật hay dữ liệu cá nhân vào bảng. Với một endpoint nhạy cảm, có thể giữ reference được phép để đúng owner truy cập. Người đọc hồ sơ cần biết **cần bằng chứng gì**, không cần nhận mọi chi tiết kỹ thuật của hệ thống.

### 3.3 Inventory giả định của tình huống BW_SCOPE_01

Tên bắt đầu `ZL_` bên dưới chỉ là mã minh họa, không phải SAP Business Content, CDS chuẩn hoặc object đã được tạo.

| Mã | Thành phần / vai trò trong tình huống | Dữ liệu được giữ ở đâu? | Kết luận hiện có |
|---|---|---|---|
| N1 | ERP1/client100 cung cấp C100 và C200 | Hệ thống nguồn tổng hợp | Có fixture S0, chưa kiểm nguồn thật |
| N2 | ERP2/client200 cung cấp C100 | Hệ thống nguồn tổng hợp | Namespace khác N1 dù cùng C100 |
| A1 | DataSource và đường nạp N1 | Định nghĩa thu nhận; đích nạp phải ghi riêng | Capability/delta thực tế chưa kiểm |
| A2 | DataSource và đường nạp N2 | Như A1 | Không suy từ khả năng của A1 |
| P1 | `ZL_FIN_RAW`, ADSO tiếp nhận giả định | Persistence do BW quản lý theo thiết kế lab | Không cộng dòng raw vào số current |
| P2 | `ZL_FIN_CORE`, ADSO current đã chuẩn hóa | Persistence do BW quản lý theo thiết kế lab | Đang có readback P0, chưa đủ cut S0 |
| V1 | `ZL_FIN_EXT`, Open ODS View nhánh đề xuất | Không persist trong bản thân view; storage dưới phải xác minh | Chưa đưa vào route được chứng nhận |
| M1 | `ZL_FIN_CP`, CompositeProvider | Không persist riêng; đọc các nhánh đã xác định | Phải chứng minh nhánh union không chồng scope |
| Q1 | `ZL_FIN_Q`, BW Query | Định nghĩa phân tích; không phải kho giao dịch riêng | Cần phiên bản, filter, biến và audience |
| C1 | SAC dùng live tới Q1 trong bản thiết kế | Đọc dữ liệu qua route Q1; artifact/cache xét riêng | Live không chữa được P0 đang thiếu |
| C2 | Bản model import trong công cụ báo cáo, nếu chọn | Bản copy tại consumer theo lịch nhập riêng | Không nằm trong nghiệm thu C1 |
| O1 | Process chain và hồ sơ vận hành | Metadata/lịch sử vận hành; không phải business fact | Cần chứng cứ phụ thuộc và kết quả từng bước |

Đừng đọc bảng thành lời khẳng định hệ thống thật đang có mọi thành phần. Đây là vật liệu cho bài tập xác định ranh giới. Một khảo sát thực tế có thể tìm ra nhiều hoặc ít object hơn; quy tắc là ghi đúng những gì đã có bằng chứng, không ép landscape vào bảng mẫu.

### 3.4 Sơ đồ ranh giới để đọc cùng inventory

Sơ đồ dưới đây biểu diễn **thiết kế tổng hợp BW_SCOPE_01**, không phải quan sát một runtime. Mũi tên liền là đường dữ liệu persist/live được dùng làm giả thuyết của tình huống; nét đứt là nhánh đề xuất, copy chưa xác minh hoặc phụ thuộc điều phối cần bằng chứng riêng. Một cạnh trên sơ đồ không cấp quyền kết nối hay thực hiện đường đó.

```mermaid
flowchart LR
  N1["N1: ERP1 / client100"] --> A1["A1: DataSource và đường nạp"]
  N2["N2: ERP2 / client200"] --> A2["A2: DataSource và đường nạp"]
  A1 --> P1["P1: ZL_FIN_RAW - ADSO tiếp nhận"]
  A2 --> P1
  P1 --> P2["P2: ZL_FIN_CORE - ADSO current"]
  P2 --> M1["M1: ZL_FIN_CP - mô hình ảo"]
  X1["X1: storage nguồn ngoài chưa xác minh"] -.-> V1["V1: ZL_FIN_EXT - Open ODS View đề xuất"]
  V1 -.-> M1
  M1 --> Q1["Q1: ZL_FIN_Q - hợp đồng Query"]
  Q1 --> C1["C1: consumer SAC live giả định"]
  Q1 -.-> C2["C2: phương án model import chưa xác minh"]
  O1["O1: điều phối và hồ sơ chain"] -.-> A1
  O1 -.-> A2
  O1 -.-> P2
```

Đọc sơ đồ theo hai lượt: từ C1 trở lại N1/N2 để tìm phạm vi cần đối chiếu; rồi từ P2/M1 đi tới các nhánh tiêu thụ để nhận ra tác động dùng chung. P1 và P2 là hai điểm persist nhưng không tạo hai tập nghiệp vụ được phép cộng vào nhau; M1 và V1 không thêm bản persist của riêng chúng. Với C2 hoặc V1, giữ kết luận UNVERIFIED cho tới khi có hợp đồng và bằng chứng của chính nhánh đó, không dùng kết quả kiểm C1 để lấp chỗ trống.

## 4. Tách “live”, “ảo”, “replica” và “đúng mốc”

### 4.1 Một kết nối live không xóa độ trễ phía trước

SAP nêu SAC BW live dùng BW Query Interface qua InA để tiêu thụ dữ liệu. Từ đó không suy được Query đang đọc trực tiếp giao dịch ERP hiện tại: Query có thể đọc lớp BW đã nạp trước đó. Phải mô tả hai đoạn riêng: **nguồn → dữ liệu BW** và **BW Query → consumer**. [SAP Help: SAP Analytics Cloud, BW Live Connection Support](https://help.sap.com/docs/SUPPORT_CONTENT/bwfe/3354605848.html).

Trong tình huống này, ở 18:05 người xem refresh báo cáo live, nhưng bộ dữ liệu consumer-visible P0 chỉ đủ đến mốc 17:30. Nếu SLA lab yêu cầu tuổi cutoff không quá 10 phút, phép tính là:

- Thời điểm quan sát Q = 18:05.
- Cutoff đã chứng minh của P0 = 17:30.
- Tuổi cutoff P0 = 35 phút, vượt ngưỡng 10 phút.
- Ảnh chuẩn S0 cần bao phủ tới 18:00; nếu được chứng minh đầy đủ thì tuổi = 5 phút.

Không dùng “lần refresh 18:05” để gán tuổi dữ liệu bằng 0. Các mốc đều cùng ngày 30/11/2026 và cùng UTC+07 trong ví dụ. Đây là giả định SLA của lab, không phải giới hạn mặc định SAP.

### 4.2 Truy cập ảo không tạo snapshot nguồn bất biến

Đọc qua view ảo có thể trả ảnh nguồn tại một thời điểm khác với bản đã persist. Đường đó có thể hợp lệ cho câu hỏi “hiện tại”, nhưng chưa chắc phù hợp với báo cáo đã chốt tại 18:00. Nếu nguồn đổi trong khi người dùng drill, cần biết cơ chế nhất quán mà hệ thống và route thực tế hỗ trợ; không tự giả định một transaction snapshot xuyên tất cả object.

Với fixture ở mục 5:

- P1 là bản sao đã đối chiếu với S0 tại cut 18:00.
- S1 là ảnh nguồn khác ở 18:10, có sửa tiền và thêm dòng.
- So một readback S1 với expected S0 không cho phép kết luận cơ chế ảo làm sai dữ liệu. Trước hết là **khác hợp đồng ảnh**.
- Nếu yêu cầu chính là S1, phải dựng expected S1, đổi manifest và giữ lịch sử kết luận S0; không đổi âm thầm chuẩn cũ cho khớp candidate.

Một nguồn ngoài tạm thời không sẵn sàng cũng là dependency dịch vụ. Tài liệu BW/4HANA nêu tình huống nguồn Open ODS View không sẵn sàng có thể làm truy vấn liên quan trên CompositeProvider lỗi. Điều cần mang vào phạm vi là availability, owner và cách xử lý báo cáo thiếu nguồn, không phải một thao tác tắt nguồn để làm màn hình xanh. [SAP Help: Suppress Read Access for Unavailable Sources Temporarily](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/8a84cb9d15e643cdb509faa457467115.html).

### 4.3 Import tạo thêm một ranh giới dữ liệu

Nếu consumer dùng import, hồ sơ phải có job hoặc ảnh nhập riêng, data cut, biến/filter và expected của bản copy đó. Không lấy bằng chứng live của C1 để chứng nhận model import C2. Việc một công cụ có hỗ trợ cả hai kiểu không làm chúng cùng storage hoặc cùng vòng đời cập nhật. [SAP Help: Import Data Connection Overview Diagram](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/5339a2395ccd4befb047c625a15f8481.html).

Cũng không dùng câu “live nên không có dữ liệu nào rời hệ thống” như kết luận an toàn toàn diện. Báo cáo, export, artifact và cache có thể thuộc chính sách riêng. Bài chỉ mô hình hóa tập dữ liệu hợp đồng và không thực hiện export thật.

### 4.4 Query và đường SQL khác nhau là hai hợp đồng cần kiểm

BW Query có thể kết hợp các yếu tố như characteristics/key figures, filter, biến, restricted hoặc calculated key figure và cấu trúc phân tích. Nếu đọc một view bên dưới, không mặc nhiên nhận cùng các yếu tố đó. Cần inventory phần semantics nào được thực hiện ở Query và phần nào ở provider. [SAP Help: Modeling Analytic Queries](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3281b40a1b8f409b9c72a0f980e14af2.html).

Tương tự, bằng chứng quyền phải theo đúng route đã duyệt. Một user được xem Query không tự cho phép chia sẻ cho họ bảng raw; một kết quả SQL đúng tiền cũng chưa chứng minh người xem Query sẽ có cùng phạm vi. Nếu đề xuất dùng Datasphere như lớp downstream, ghi đó là route cần xác minh riêng về capability, semantics, identity và readback, không coi là đã được phép chỉ vì module cũng có chương Datasphere.

## 5. Fixture: có đủ tổng nhưng chưa đủ phạm vi kho

### 5.1 Hợp đồng dữ liệu của BW_SCOPE_01

Nhóm cần đối chiếu **dòng nhật ký current** đã ghi sổ, ledger `0L`, ngày hạch toán trong khoảng nửa mở `[2026-11-01, 2026-12-01)`. Dữ liệu nguồn tổng hợp S0 được chốt tới 18:00 ngày 30/11/2026 UTC+07. Tập dữ liệu đã được cung cấp độc lập cho bài; không có câu SQL nào ở đây truy xuất hệ thống thật.

Phạm vi namespace:

- ERP1/client100: company C100 và C200.
- ERP2/client200: company C100.
- Company C300 của ERP1 nằm ngoài sản phẩm.

Một dòng được nhận dạng bằng:

`sourceSystem + sourceClient + ledger + company + fiscalYear + document + item`

Giữ các thành phần là chuỗi, bao gồm số 0 đầu. `R01` là nhãn giúp đọc bài, không phải khóa nghiệp vụ và không tham gia payload so sánh. Ngày ghi sổ, account, amount và currency là payload; biến đổi chúng cần được phát hiện ngay cả khi key không đổi.

Đơn vị trong code và bảng là `signedMinor`: VND scale 0, USD scale 2 theo hợp đồng lab. Vì vậy USD 12345 minor là 123,45 USD, không phải 12.345 USD nguyên. Dấu âm đã có sẵn, không đổi dấu chứng từ đảo thêm một lần. Không cộng VND với USD thành một tổng tiền duy nhất.

### 5.2 Bảng nguồn S0 đủ để tự giải

Tất cả dòng có ledger 0L, năm 2026 và status POSTED. Dòng có cùng document nhưng khác namespace vẫn là dòng hợp lệ khác nhau.

| Nhãn | System/client | Company | Document/item | Ngày hạch toán | Account | signedMinor | Currency | Vai trò |
|---|---|---|---|---|---|---:|---|---|
| R01 | ERP1/100 | C100 | 000001/001 | 2026-11-01 | 4000 | 1200000 | VND | Phát sinh |
| R02 | ERP1/100 | C100 | 000001/002 | 2026-11-01 | 4000 | -200000 | VND | Dòng điều chỉnh cùng chứng từ |
| R03 | ERP1/100 | C100 | 000002/001 | 2026-11-02 | 4000 | 0 | VND | Dòng 0 phải còn key |
| R04 | ERP1/100 | C100 | 000003/001 | 2026-11-30 | 4000 | 300000 | VND | Ghi sổ 17:40 |
| R05 | ERP1/100 | C100 | 000004/001 | 2026-11-30 | 4000 | -300000 | VND | Đảo R04, ghi sổ 17:45 |
| R06 | ERP1/100 | C200 | 000005/001 | 2026-11-03 | 4000 | 12345 | USD | Phát sinh |
| R07 | ERP1/100 | C200 | 000006/001 | 2026-11-03 | 4000 | -345 | USD | Điều chỉnh |
| R08 | ERP1/100 | C200 | 000007/001 | 2026-11-04 | 4000 | 500 | USD | Phát sinh |
| R09 | ERP2/200 | C100 | 000001/001 | 2026-11-05 | 4000 | 500000 | VND | Trùng mã document với ERP1, không trùng key |
| R10 | ERP2/200 | C100 | 000008/001 | 2026-11-05 | 4000 | 250000 | VND | Phát sinh |
| R11 | ERP1/100 | C300 | 000009/001 | 2026-11-06 | 4000 | 700000 | VND | Ngoài company scope |
| R12 | ERP1/100 | C100 | 000010/001 | 2026-12-01 | 4000 | 900000 | VND | Ngoài khoảng ngày |

Trong fixture, R01/R02/R03/R06–R10 đã có trước 17:30. R04/R05 là hai phát sinh thuộc phạm vi nhưng sau mốc P0. Thời điểm này chỉ giúp giải thích lý do P0 chưa phủ S0; ngày hạch toán và thời điểm thay đổi nguồn vẫn là hai khái niệm khác nhau.

Tập được chọn từ 12 dòng có 10 dòng R01–R10. Bảng kiểm độc lập theo namespace:

| System/client/company | Dòng | signedMinor VND | signedMinor USD | Giải thích |
|---|---:|---:|---:|---|
| ERP1/100/C100 | 5 | 1000000 | Không có nhóm | 1200000 − 200000 + 0 + 300000 − 300000 |
| ERP1/100/C200 | 3 | Không có nhóm | 12500 | 12345 − 345 + 500 |
| ERP2/200/C100 | 2 | 750000 | Không có nhóm | 500000 + 250000 |
| Toàn scope | 10 | 1750000 | 12500 | Hai tổng tiền riêng, không cộng chéo currency |

Từ bảng này còn tính được tổng dương VND 2250000, tổng âm VND −500000; USD dương 12845, âm −345. Một dòng 0 không đóng góp tiền nhưng vẫn là một phần của hợp đồng đầy đủ.

### 5.3 Candidate là những giả thuyết độc lập

Không áp dồn các ca dưới đây. Mỗi ca bắt đầu lại từ expected S0 hoặc từ ảnh được chỉ rõ.

| Ca | Candidate | Kết quả phải nhận diện |
|---|---|---|
| A | P0 thiếu R04 và R05 | 8 key; thiếu 2 dù VND1750000/USD12500 vẫn bằng chuẩn |
| B | P1 đủ R01–R10 | 10 key/payload đúng với S0; chỉ PASS fixture tại S0 |
| C | Union toàn P1 với toàn expected S0 | 20 dòng; 10 bản sao dư; tiền gấp đôi |
| D | Đổi R01 thêm 100 và R02 giảm thêm 100 | 10 key; tiền không đổi; sai payload 2 key |
| E | Bỏ R03 bằng 0 | 9 key; tiền không đổi; thiếu 1 |
| F | Dùng nguồn S1 tại 18:10 cho hợp đồng S0 | Context khác cut; không PASS trước khi thống nhất chuẩn |
| G | Thêm R11 ngoài company scope vào P1 | Dòng ngoài phạm vi; không lọc candidate rồi giả vờ đủ |
| H | Chỉ giữ amount dương từ expected S0 | 6 key; mất 4, gồm dòng 0 và 3 dòng âm |
| I | Đổi currency của R06 sang VND | 10 key nhưng sai payload/đơn vị, hai tổng lệch |
| J | Bỏ sourceSystem/client khỏi key khi dùng Map overwrite | Hai namespace bị gộp; mất R01 trong thứ tự fixture |

S1 được định nghĩa tách biệt: thay R01 thành 1250000, thay R07 thành −445, thêm R13 = ERP1/100/C200/000011/001, ngày 30/11, account4000, +100 USD minor. S1 có 11 dòng, VND1800000/USD12500. Tổng USD vẫn như S0 nhưng đó không phải cùng bộ chứng từ hoặc cùng payload.

### 5.4 Vì sao đây là phép kiểm kiến trúc, không chỉ phép cộng

- A buộc hồ sơ chỉ ra ai chịu trách nhiệm độ đầy đủ từ nguồn đến tập BW consumer-visible. Không thể đổ cho SAC chỉ vì lỗi được thấy ở báo cáo.
- C buộc thiết kế CompositeProvider chứng minh các nhánh union không chồng population. Hai nhánh có tên khác nhau chưa chắc độc lập.
- D buộc tìm quy tắc biến đổi/payload, không kết luận mọi lớp đều đúng từ một số tổng.
- F buộc quyết định sản phẩm cần ảnh S0 hay hiện tại S1. Chọn công nghệ không giải quyết hộ câu hỏi đó.
- J buộc phạm vi hợp nhất giữ namespace. Kho nhiều hệ thống không thể dùng một bộ khóa chỉ hợp lệ ở một nguồn.

Một sơ đồ ranh giới tốt giúp giao đúng phát hiện cho đúng owner; nó không tự chứng minh pipeline đúng. Fixture cung cấp các phản ví dụ để phát hiện khi hồ sơ chưa đủ cụ thể.

## 6. Oracle trong bộ nhớ để kiểm lại hồ sơ phạm vi

Mã dưới đây là **mô hình kiểm chứng của bài**, không mô phỏng đầy đủ thuật toán ADSO, DTP, change log, delta queue, transaction hay authorization của SAP. Các ảnh source/target được nhập như dữ kiện tổng hợp. Không dùng kết quả này để khẳng định đã xác thực manifest, đã đọc Query thật hoặc đã đo độ trễ thật.

Có thể đọc và tính trên giấy trước, rồi chạy JavaScript trong môi trường học tập. `compare` giữ số dòng raw và duplicate trước khi so payload; không dùng `DISTINCT` để che lỗi. Context phải khớp trước khi một phép so được diễn giải như nghiệm thu cùng hợp đồng.

```javascript
'use strict';
const assert = (ok, msg) => { if (!ok) throw new Error(msg); };
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const make = (id,sys,client,company,doc,item,date,minor,currency) => ({
  id, sourceSystem:sys, sourceClient:client, ledger:'0L', company,
  fiscalYear:'2026', document:doc, item, postingDate:date,
  account:'4000', signedMinor:minor, currency, status:'POSTED'
});
const raw = [
  make('R01','ERP1','100','C100','000001','001','2026-11-01',1200000,'VND'),
  make('R02','ERP1','100','C100','000001','002','2026-11-01',-200000,'VND'),
  make('R03','ERP1','100','C100','000002','001','2026-11-02',0,'VND'),
  make('R04','ERP1','100','C100','000003','001','2026-11-30',300000,'VND'),
  make('R05','ERP1','100','C100','000004','001','2026-11-30',-300000,'VND'),
  make('R06','ERP1','100','C200','000005','001','2026-11-03',12345,'USD'),
  make('R07','ERP1','100','C200','000006','001','2026-11-03',-345,'USD'),
  make('R08','ERP1','100','C200','000007','001','2026-11-04',500,'USD'),
  make('R09','ERP2','200','C100','000001','001','2026-11-05',500000,'VND'),
  make('R10','ERP2','200','C100','000008','001','2026-11-05',250000,'VND'),
  make('R11','ERP1','100','C300','000009','001','2026-11-06',700000,'VND'),
  make('R12','ERP1','100','C100','000010','001','2026-12-01',900000,'VND')
];
const keyFields = ['sourceSystem','sourceClient','ledger','company',
                   'fiscalYear','document','item'];
const key = r => JSON.stringify(keyFields.map(f=>r[f]));
const payload = r => JSON.stringify([
  r.postingDate,r.account,r.signedMinor,r.currency,r.status
]);
function validate(rows) {
  for (const r of rows) {
    for (const f of keyFields) {
      assert(typeof r[f]==='string' && r[f].trim()!=='' ,'INVALID_KEY_'+f);
    }
    assert(Number.isSafeInteger(r.signedMinor),'INVALID_AMOUNT');
    assert(['VND','USD'].includes(r.currency),'INVALID_CURRENCY');
    assert(typeof r.postingDate==='string' &&
      /^2026-(11|12)-\d{2}$/.test(r.postingDate),'INVALID_DATE_FORMAT');
    assert(r.status==='POSTED','INVALID_STATUS');
  }
}
const scopes = new Set(['ERP1|100|C100','ERP1|100|C200','ERP2|200|C100']);
const scopeKey = r => [r.sourceSystem,r.sourceClient,r.company].join('|');
const inScope = r => scopes.has(scopeKey(r)) && r.ledger==='0L' &&
  r.fiscalYear==='2026' && r.postingDate>='2026-11-01' &&
  r.postingDate<'2026-12-01';
function totals(rows) {
  const x={VND:0,USD:0};
  for (const r of rows) x[r.currency]+=r.signedMinor;
  return x;
}
function grouped(rows) {
  const m=new Map();
  for (const r of rows) {
    const k=JSON.stringify([r.sourceSystem,r.sourceClient,r.company,r.currency]);
    const g=m.get(k)||{rows:0,net:0}; g.rows++;g.net+=r.signedMinor;m.set(k,g);
  }
  return [...m].sort((a,b)=>a[0].localeCompare(b[0]));
}
function index(rows) {
  const m=new Map();
  for (const r of rows) { const k=key(r); const a=m.get(k)||[];a.push(r);m.set(k,a); }
  return m;
}
function compare(expected, actual) {
  validate(expected);validate(actual);
  const e=index(expected), a=index(actual);
  assert([...e.values()].every(v=>v.length===1),'EXPECTED_DUPLICATE');
  const missing=[...e.keys()].filter(k=>!a.has(k));
  const extra=[...a.keys()].filter(k=>!e.has(k));
  const copies=[...a.values()].reduce((s,v)=>s+v.length-1,0);
  const changed=[...e.keys()].filter(k=>a.has(k) && a.get(k).length===1 &&
    payload(e.get(k)[0])!==payload(a.get(k)[0]));
  const outside=actual.filter(r=>!inScope(r)).length;
  const pass=missing.length===0&&extra.length===0&&copies===0&&
    changed.length===0&&outside===0;
  return {rows:actual.length,keys:a.size,missing:missing.length,extra:extra.length,
    copies,changed:changed.length,outside,totals:totals(actual),pass};
}
const S0=raw.filter(inScope);
validate(raw);
assert(raw.length===12&&S0.length===10,'SELECTION');
assert(same(totals(S0),{VND:1750000,USD:12500}),'S0_TOTALS');
assert(same(grouped(S0).map(([,v])=>v),[
  {rows:5,net:1000000},{rows:3,net:12500},{rows:2,net:750000}
]),'S0_GROUPS');
const P0=clone(S0.filter(r=>!['R04','R05'].includes(r.id)));
const P1=clone(S0);
const D=clone(S0); D[0].signedMinor+=100;D[1].signedMinor-=100;
const E=clone(S0.filter(r=>r.id!=='R03'));
const G=[...clone(S0),clone(raw.find(r=>r.id==='R11'))];
const H=clone(S0.filter(r=>r.signedMinor>0));
const I=clone(S0);I.find(r=>r.id==='R06').currency='VND';
const shortKey=r=>JSON.stringify([r.ledger,r.company,r.fiscalYear,r.document,r.item]);
const J=[...new Map(S0.map(r=>[shortKey(r),clone(r)])).values()];
const S1=clone(S0);
S1.find(r=>r.id==='R01').signedMinor=1250000;
S1.find(r=>r.id==='R07').signedMinor=-445;
S1.push(make('R13','ERP1','100','C200','000011','001','2026-11-30',100,'USD'));
assert(same(totals(S1),{VND:1800000,USD:12500}),'S1_TOTALS');
const cases={A:P0,B:P1,C:[...clone(P1),...clone(S0)],D,E,F:S1,G,H,I,J};
const expectedMetrics={
 A:[8,8,2,0,0,0,0,1750000,12500,false],
 B:[10,10,0,0,0,0,0,1750000,12500,true],
 C:[20,10,0,0,10,0,0,3500000,25000,false],
 D:[10,10,0,0,0,2,0,1750000,12500,false],
 E:[9,9,1,0,0,0,0,1750000,12500,false],
 F:[11,11,0,1,0,2,0,1800000,12500,false],
 G:[11,11,0,1,0,0,1,2450000,12500,false],
 H:[6,6,4,0,0,0,0,2250000,12845,false],
 I:[10,10,0,0,0,1,0,1762345,155,false],
 J:[9,9,1,0,0,0,0,550000,12500,false]
};
for (const [name,rows] of Object.entries(cases)) {
 const c=compare(S0,rows);
 const got=[c.rows,c.keys,c.missing,c.extra,c.copies,c.changed,c.outside,
            c.totals.VND,c.totals.USD,c.pass];
 assert(same(got,expectedMetrics[name]),'CASE_'+name);
 console.log(name,JSON.stringify(c));
}
const context0={cut:'S0_1800',rule:'RULE1',scope:'SCOPE1',audience:'U_ALL'};
const context1={...context0,cut:'S1_1810'};
const sameContext=(a,b)=>['cut','rule','scope','audience'].every(k=>a[k]===b[k]);
assert(!sameContext(context0,context1),'CONTEXT_MISMATCH');
assert(compare(S1,S1).pass,'S1_OWN_CONTRACT');
const ageMinutes=(observed,cut)=>(Date.parse(observed)-Date.parse(cut))/60000;
assert(ageMinutes('2026-11-30T18:05:00+07:00','2026-11-30T17:30:00+07:00')===35,'P0_AGE');
assert(ageMinutes('2026-11-30T18:05:00+07:00','2026-11-30T18:00:00+07:00')===5,'S0_AGE');
const audience={
 U_A:new Set(['ERP1|100|C100']),U_B:new Set(['ERP1|100|C200']),
 U_ALL:new Set(scopes),U_NONE:new Set()
};
const permitted=(rows,u)=>rows.filter(r=>audience[u].has(scopeKey(r)));
assert(permitted(S0,'U_A').length===5&&totals(permitted(S0,'U_A')).VND===1000000,'AUD_A');
assert(permitted(S0,'U_B').length===3&&totals(permitted(S0,'U_B')).USD===12500,'AUD_B');
assert(permitted(S0,'U_NONE').length===0,'AUD_NONE');
assert(compare(S0,clone(S0).reverse()).pass,'ORDER_INDEPENDENT');
function rejected(f,label) {let failed=false;try{f();}catch{failed=true;}assert(failed,label);}
const badKey=clone(S0);badKey[0].sourceClient=null;
rejected(()=>compare(S0,badKey),'NULL_KEY_NOT_REJECTED');
const badMoney=clone(S0);badMoney[0].signedMinor=null;
rejected(()=>compare(S0,badMoney),'NULL_AMOUNT_NOT_REJECTED');
const badCurrency=clone(S0);badCurrency[0].currency='';
rejected(()=>compare(S0,badCurrency),'EMPTY_CURRENCY_NOT_REJECTED');
rejected(()=>compare([...S0,S0[0]],S0),'BAD_EXPECTED_NOT_REJECTED');
console.log('ALL_SYNTHETIC_SCOPE_ASSERTIONS_PASSED');
```

### 6.1 Đọc kết quả và giới hạn của phép so

Kết quả phải có A thiếu hai khóa, D sai hai payload, E thiếu một khóa 0 và C có mười bản sao dư. `changed` chỉ so payload cho các key có đúng một dòng actual. Nếu actual có trùng, phải xử lý phát hiện trùng trước; không diễn giải `changed=0` của C thành mọi payload đều đã được chứng nhận.

Cổng ngoài phạm vi kiểm trên actual raw. G không được làm sạch bằng cách lọc R11 trước khi đếm, vì như vậy sẽ xóa bằng chứng target hoặc route đã cung cấp quá scope. Tương tự, không sửa key để J trông duy nhất: J đã đánh mất dòng do namespace bị cắt.

Với F, phép so số học vẫn hữu ích để thấy một extra key và hai payload đổi. Tuy nhiên, kết luận nghiệp vụ đầu tiên là context S1 khác S0. `pass=false` trong phép so không phải lời khẳng định hệ thống không thể trả S1; S1 so với expected S1 đạt theo chính hợp đồng của nó. Phải lưu hai hồ sơ, không trộn cut.

Hàm kiểm ngày chỉ giới hạn định dạng hằng fixture tháng 11/12, không phải bộ validator lịch cho input ngoài bài. Oracle cũng không mô hình hóa tương thích connector, tính nhất quán xuyên nguồn, hiệu lực phân quyền, quá trình activation, retention hay biến Query. Các điều kiện đó còn cần bằng chứng riêng nếu triển khai thật.

### 6.2 Tự đối chiếu thêm bốn phép tính

1. **P0:** bỏ +300000 và −300000 nên VND không đổi; count từ 10 xuống 8. Hai khóa vẫn thiếu dù total đúng.
2. **H:** bỏ R02, R05, R07 và R03 nên chỉ còn sáu dòng dương. VND tăng 500000, USD tăng 345 so với net chuẩn.
3. **I:** chuyển R06 12345 từ USD sang VND làm VND1750000 thành 1762345 và USD12500 thành 155. Đây không phải chuyển đổi tỷ giá hợp lệ.
4. **J:** Map giữ R09 cho short key trùng R01. Vì mất R01 1200000 VND, tổng VND còn 550000; đây không phải chứng từ bị xóa ở nguồn.

Thành công của code chỉ xác nhận các invariant đã viết với dữ kiện này. Không có “tối ưu BW”, “live source”, “exactly-once” hay permission enforcement thật nào được thực thi trong phép kiểm.

## 7. Ra quyết định giữ, tái dùng hay mở rộng mà không vượt bằng chứng

### 7.1 So phương án theo cổng, không theo khẩu hiệu

Nhóm có thể cân nhắc bốn hướng cho BW_SCOPE_01. Mục đích bảng không phải chọn kiến trúc tốt nhất cho mọi tổ chức mà làm rõ câu hỏi và điều kiện của dự án hiện tại.

| Phương án | Lợi ích có thể kiểm | Điều kiện phải xác minh | Kết luận trong lab |
|---|---|---|---|
| Giữ đường BW hiện có, sửa phạm vi dữ liệu trong kế hoạch được duyệt | Tái dùng semantics và tuyến bàn giao đã có | Bằng chứng P1 đủ S0, namespace, runtime Query, quyền và vận hành | Ứng viên cho sản phẩm S0, chưa được phép thực hiện |
| Bổ sung nhánh ảo đọc nguồn hiện tại | Có thể phục vụ câu hỏi current khác | Capability cụ thể, cut xuyên nguồn, tải nguồn và availability | Tách hợp đồng S1; không dùng để âm thầm thay S0 |
| Tạo thêm bản import ở consumer | Bản copy phục vụ nhu cầu consumer đã chốt | Lịch nhập, cut, lỗi/replay, lưu giữ, audience và expected riêng | Ngoài nghiệm thu route live ban đầu |
| Dùng downstream mới như Datasphere | Có thể tái dùng dữ liệu cho sản phẩm khác | Route hỗ trợ, semantics, quyền, scope chia sẻ và trách nhiệm mới | Hạng mục riêng cần xem xét, không mở rộng mặc định |

Điểm quyết định trong fixture là nhu cầu có ảnh S0 tái lập và giữ dấu vết đối soát, không phải vì persistent luôn tốt hơn virtual. Với câu hỏi current, điều kiện tải và nhất quán khác, nhánh ảo có thể là ứng viên hợp lý. Nhưng việc đánh giá đó phải có ngân sách đo được duyệt và không được dùng prototype nhanh để bỏ qua cổng dữ liệu.

Không điền chi phí, dung lượng, RPO/RTO hoặc thời gian Query thật bằng ước lượng không có nguồn. Có thể đặt ô `UNVERIFIED` kèm người cung cấp và phép đo dự kiến. Số liệu fixture không được tái sử dụng làm benchmark sản xuất.

### 7.2 Phân ranh trách nhiệm trong hồ sơ

| Chủ thể của tình huống | Chịu trách nhiệm xác nhận | Không được suy rộng |
|---|---|---|
| Chủ nguồn ERP1/ERP2 | Công thức nguồn, scope, key, dấu, mốc có thể dựng lại và capability cung cấp | Không ký thay cách Query tổng hợp hoặc persona consumer |
| Chủ dữ liệu BW | Mapping, modeling properties có hiệu lực, tập consumer-visible và đối chiếu P0/P1 | Không coi job hoàn tất là chữ ký business |
| Chủ mô hình/Query | Hợp đồng provider, biến/filter, currency và grain output | Không ký thay độ đầy đủ của nguồn chưa có bằng chứng |
| Chủ báo cáo | Route/client, biến thực dùng, identity, coverage và đối chiếu expected theo persona | Không lấy màn hình quản trị thay dữ liệu người xem |
| Vận hành | Lịch và phụ thuộc, cảnh báo, điều kiện phục hồi được duyệt, retention và bằng chứng run | Không tự nới scope, quyền hoặc công thức để đóng sự cố |
| Người phê duyệt sản phẩm | Chấp nhận phạm vi và ngoại lệ còn mở theo quy trình tổ chức | Không làm biến mất thực tế thiếu hai khóa ở P0 |

Các vai trò có thể do ít người hơn đảm nhiệm ở một nhóm nhỏ, nhưng các chữ ký vẫn phải có nghĩa tách biệt. “Cả nhóm đồng ý” không thay danh sách bằng chứng bắt buộc và owner của từng phần chưa xác minh.

### 7.3 Process chain là ranh giới vận hành phải có trong scope

SAP dùng process chain để tự động điều phối các quá trình; DTP là một ví dụ quy trình liên quan nạp dữ liệu. Vì vậy inventory phải liên kết được object dữ liệu với chain và các bước phụ thuộc thực tế, không chỉ ghi “chạy ban đêm”. [SAP Help: Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/7bd4313b38bea774e10000000a114084.html).

Trong thiết kế lab, một bản công bố phải chờ cả hai nguồn đủ cùng manifest; nếu ERP2 chưa sẵn sàng thì không dùng dữ liệu ERP1 mới ghép với ERP2 cũ mà vẫn gắn cùng nhãn cut. Cũng không suy rằng mỗi chuỗi SAP tự có cổng đối soát tự thiết kế trong bài. Phép kiểm key/payload và quyết định phát hành phải được gắn với cơ chế được xác minh riêng.

Để không tăng scope tùy tiện, hồ sơ chỉ cần mô tả: phụ thuộc bắt buộc, ai cung cấp bằng chứng, điều kiện giữ HOLD và người có quyền quyết định phục hồi. Không cần thực hiện một lần retry hoặc reset để “kiểm tra xem sao”.

## 8. Sản phẩm mẫu: biên bản phạm vi và phát hiện P0

### 8.1 Chuỗi làm việc từ nhu cầu tới bàn giao

Chủ báo cáo đưa yêu cầu dòng thực tế tháng 11 tới cut 18:00. Người khảo sát chốt namespace và grain, lập inventory N1–O1, xác định P0 là tập đang được route consumer-visible giả định phục vụ. So với S0, P0 thiếu R04/R05 dù hai tổng tiền đều khớp. Hồ sơ giữ HOLD độ đầy đủ và độ mới, giao chủ kho cùng chủ nguồn xác minh đường nạp. Bản P1 được cung cấp như ca sửa độc lập trong bộ nhớ cho phép chứng minh dữ liệu đúng S0; nó chưa chứng minh đã sửa runtime.

Bốn lựa chọn thiết kế quan trọng:

| Lựa chọn | Lý do | Bằng chứng trong bài |
|---|---|---|
| Dùng namespace bảy trường | Company/document của hai nguồn có thể giống nhau | J làm mất R01 nếu cắt sourceSystem/client |
| Giữ expected S0 độc lập với P0/P1 | Nếu lấy target làm chuẩn sẽ không thấy thiếu | A có total đúng nhưng missing=2 |
| Tách data cut khỏi giờ refresh | Live chỉ là một đoạn đường | P0 tuổi 35 phút ở Q18:05, không phải 0 |
| Tách route Query khỏi copy/import hoặc SQL khác | Semantics và vòng đời cập nhật có thể khác | C2 và nhánh downstream chưa được nghiệm thu C1 |

Nhánh ngoại lệ cần giữ: nếu nguồn không dựng lại được S0, không được kết luận P1 đầy đủ tại S0 chỉ từ count; ghi UNKNOWN cho phần đó. Nếu phát hiện C300 thật sự phải thuộc sản phẩm, cần hợp đồng scope mới và expected mới, không đổi R11 thành hợp lệ chỉ để ca G đạt. Nếu user chỉ có quyền ERP1/C100, expected phải là năm dòng của U_A, không phải toàn mười dòng.

### 8.2 Phiếu bàn giao mẫu

```text
Artifact: BW_SCOPE_01 / DESIGN_AND_SYNTHETIC_EVIDENCE_ONLY
Module: SAP_DATA_ANALYTICS / BW4HANA architecture
Business product: posted actual journal items, posting month 2026-11
Scope: ERP1/100/C100,C200 and ERP2/200/C100; ledger0L; year2026
Data identity: sourceSystem+sourceClient+ledger+company+year+document+item
Amount contract: signedMinor, VND scale0, USD scale2; no FX conversion
Required source cut: S0, 2026-11-30T18:00:00+07:00
Observation instant used for age calculation: 18:05+07
Expected: 10 keys; VND1750000; USD12500 minor
P0 observed fixture: 8 keys; VND1750000; USD12500
Missing: R04 and R05; duplicate0; changed0 on common unique keys
P0 coverage cut: 17:30+07; age35min; lab limit10min
Data decision P0: HOLD; matching totals do not imply completeness
P1 fixture: 10 keys, missing0/extra0/copies0/changed0/outside0
Data decision P1: PASS for supplied S0 fixture only
Architecture candidate: retain governed BW route for frozen S0 product
Virtual-current option: separate S1 contract; not an approved substitution
Consumer/runtime/authorization evidence: NOT_EXECUTED / UNVERIFIED
Operational release: HOLD until required real evidence is approved
Next owner: source owners + BW data owner; Query/consumer owners separate
```

Phiếu không cần chứa endpoint hoặc mật khẩu để có ích. Khi dùng thật, evidence reference, người ký, definition/runtime version và thời điểm quan sát phải là những giá trị có thể xác minh trong phạm vi được phép. Không dùng các nhãn giả trong phiếu làm bằng chứng đã có phê duyệt hoặc native run.

### 8.3 Điều kiện đóng phần khảo sát, chưa phải hoàn tất triển khai

Có thể đóng phần **thiết kế phạm vi** khi các bên thống nhất sản phẩm, in/out scope, namespace, inventory cần thiết, trách nhiệm và danh sách bằng chứng chưa có. Có thể kết luận **PASS fixture** khi các invariant của bài đạt. Hai việc đó không đồng nghĩa **được công bố dịch vụ thật**.

Một gói bàn giao tốt còn nói rõ: điều gì buộc mở lại phạm vi? Trong tình huống này là thêm nguồn/client/company, đổi grain, đổi ngày nghiệp vụ, thêm role currency, chuyển live sang import, đưa thêm nhánh ngoài hoặc đổi chính sách tái lập lịch sử. Không nên để mọi thay đổi bị xử lý như sửa một cột nhỏ trong cùng phạm vi.

### 8.4 Tiêu chí chấp nhận của sản phẩm mẫu

Bảng Given–When–Then này hoàn tất phần quyết định của phiếu BW_SCOPE_01. Đây là quy tắc nghiệm thu được thiết kế cho fixture, không phải bằng chứng đã chạy một cổng SAP thật. Các ca A–J vẫn độc lập; không cộng phát hiện của nhiều ca thành một bộ dữ liệu mới.

| Mã | Given: đầu vào đã chốt | When: phép xem xét | Then: kết luận và phần bàn giao |
|---|---|---|---|
| AC1 | Expected S0 độc lập, đủ 10 khóa; P0 chỉ có 8 khóa | So cùng namespace, grain, cut và payload | Ghi thiếu R04/R05 và HOLD dữ liệu dù VND/USD net đều khớp; giao chủ dữ liệu BW cùng chủ nguồn xác minh coverage |
| AC2 | P1 fixture có đủ 10 khóa, không extra/copies/changed/outside | Đối chiếu từng khóa, từng nhóm company–currency và tổng | Ghi PASS fixture S0/P1; vẫn giữ runtime, quyền và vận hành UNVERIFIED, không chuyển thành cho phép publish |
| AC3 | Q=18:05, P0 chứng minh tới 17:30, yêu cầu S0 tới 18:00 và ngưỡng lab 10 phút | Tách tuổi data cut khỏi giờ refresh | Ghi tuổi P0=35 phút nên không đạt; tuổi S0=5 phút chỉ đạt tuổi nếu thực sự có bằng chứng đủ S0 |
| AC4 | U_A chỉ thuộc ERP1/100/C100 | Dựng expected cho audience U_A trước khi so kết quả | Chỉ chấp nhận 5 khóa, VND1000000; các khóa ERP1/C200 hoặc ERP2/C100 là ngoài audience, không chữa bằng cấp thêm quyền |
| AC5 | Không có bằng chứng nguồn dựng lại được ảnh S0, hoặc nghiệp vụ đổi sang current S1 | Xem yêu cầu tái lập và manifest | Giữ UNKNOWN cho khả năng tái lập S0; nếu chọn S1 phải chốt hợp đồng/expected mới, không đổi nhãn S1 thành S0 |
| AC6 | C1 chưa có runtime version/identity evidence; C2 chưa có cut và trạng thái copy | Xét điều kiện phát hành dịch vụ | Giữ HOLD phát hành, chỉ ra owner Query/consumer và owner import riêng; không suy live/import đã cùng semantics hoặc audience |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong tình huống | Cách xử lý đúng phạm vi |
|---|---|---|
| Ghi “toàn bộ dữ liệu FI” | Không có population để dựng expected | Chốt object, namespace, ledger, ngày và loại dòng trước |
| Chỉ kiểm tổng tiền toàn bộ | A thiếu cặp R04/R05 nhưng vẫn xanh | So key/payload và từng nhóm company–currency |
| Gọi live là real-time ERP | P0 cũ vẫn bị công bố là mới | Vẽ riêng nguồn→BW và BW→consumer; ghi từng cut |
| Cộng số dòng của raw, core và Query | Nhân một giao dịch qua nhiều lớp | Đếm theo grain và hợp đồng ở từng điểm, không cộng các bản biểu diễn |
| Coi mọi ADSO có cùng semantics | Readback hoặc số record bị hiểu sai | Xác minh modeling properties và đường đọc được hỗ trợ |
| Union hai nhánh mà không chốt coverage | C có 20 dòng và tiền gấp đôi | Phân vùng nguồn rõ; đo overlap theo business key |
| Dùng company/document làm key toàn kho | J gộp ERP1 và ERP2 | Giữ sourceSystem/client và các thành phần key bắt buộc |
| Đổi currency code để “quy đổi” | I biến 12345 USD minor thành 12345 VND | Chốt conversion contract riêng; không đổi nhãn amount |
| Lọc bỏ dòng âm và 0 | H mất bốn key, sai cả tiền và grain | Giữ dấu nguồn và kiểm hiện diện key dòng 0 |
| So current S1 với frozen S0 | Gán khác cut thành lỗi công nghệ | Xác minh context, lập expected/biên bản riêng |
| Ghi mọi đường dùng cùng quyền | Có thể bàn giao sai audience | Kiểm route và identity riêng, không nới quyền để làm phép so |
| Giữ sơ đồ đẹp nhưng không có owner | Sự cố nằm giữa nguồn và BW không ai nhận | Gắn bằng chứng, owner và điều kiện giữ HOLD cho mỗi ranh giới |

## Bài thực hành

Các bài dưới đây độc lập. Chỉ dùng bảng và mã tổng hợp, không kết nối hệ thống, tạo object hoặc phát tải. Khi cần một khả năng sản phẩm chưa có dữ kiện, đáp án phù hợp có thể là UNVERIFIED kèm bằng chứng cần bổ sung.

### Bài 1. Viết câu phạm vi và inventory đủ dùng

**Đầu vào:** Hợp đồng BW_SCOPE_01 và inventory N1–O1. Chủ báo cáo nói: “C100 có ở hai hệ thống nhưng cứ gộp cùng mã; trong giai đoạn đầu không cần lưu sourceSystem.”

**Đầu ra:** Viết câu grain cho bộ dữ liệu và bộ khóa cần giữ; chỉ ra một cặp dòng cụ thể phản bác đề xuất. Chọn ít nhất sáu thành phần cần có trong inventory, nêu mỗi thành phần có persist riêng hay không và một bằng chứng còn thiếu. Không tự đoán release hoặc nguồn extraction thực.

### Bài 2. Total đúng nhưng chưa được bàn giao

**Đầu vào:** S0 và P0, Q=18:05, cutoff P0=17:30, yêu cầu tới18:00, ngưỡng tuổi10 phút.

**Đầu ra:** Báo raw count, key thiếu, tổng VND/USD, tuổi cutoff của P0 và tuổi của S0 tại Q. Ghi hai câu kết luận: một câu về dữ liệu và một câu về khẳng định “SAC live nên không có độ trễ”. Chỉ rõ owner cần nhận phát hiện, không viết rằng đã chạy bù thành công.

### Bài 3. Hai bản sao đi vào cùng CompositeProvider

**Đầu vào:** Hai nhánh đều chứa đủ R01–R10 nhưng mang technical ID khác nhau. Candidate nối chúng theo kiểu union-all trong mô hình lab, không có biến đổi giá trị.

**Đầu ra:** Tính số dòng, số key phân biệt, số bản sao dư và hai tổng tiền. Viết một tiêu chí chặn trước công bố và nêu vì sao đổi tên object hoặc dùng DISTINCT chỉ trên cột hiển thị không phải cách chứng minh phạm vi nguồn đúng.

### Bài 4. Dữ liệu mới hơn không phải cùng báo cáo

**Đầu vào:** Nguồn S1 ở18:10 thay R01=1250000, R07=−445 và thêm R13 +100 USD như mục5.3. Báo cáo đã chốt expected S0.

**Đầu ra:** Tính count, VND/USD của S1, chênh lệch so S0 và các key/payload thay đổi. Đề xuất hai lựa chọn hợp đồng hợp lệ nếu nghiệp vụ muốn frozen S0 hoặc current S1; ghi giới hạn khi không dựng lại được ảnh S0. Không cộng S0 và S1 như hai kỳ phát sinh.

### Bài 5. Tách dữ liệu, audience và đơn vị

**Đầu vào:** Expected S0. U_A chỉ được ERP1/100/C100; U_B chỉ ERP1/100/C200. Candidate I đổi currency R06 sang VND; một bản báo cáo khác dùng đúng S0 nhưng trình cho U_A toàn bộ mười dòng.

**Đầu ra:** Tính expected count/totals của U_A và U_B. Tính hai tổng của I và chỉ ra key sai payload. Viết vì sao một kết quả đúng tổng toàn kho vẫn có thể không hợp lệ cho U_A. Không đề xuất cấp thêm quyền để phép so đạt.

### Bài 6. Hoàn thiện phiếu quyết định có điều kiện

**Đầu vào:** P1 đạt mọi phép kiểm fixture S0; chưa có runtime Query version, evidence mapping identity, bằng chứng nguồn có thể dựng lại S0 hoặc thông tin trạng thái cập nhật của model import C2.

**Đầu ra:** Lập phiếu gồm phần đã chứng minh, bốn mục chưa xác minh và owner tương ứng. Giữ route live và import thành hai mục riêng. Nêu ít nhất ba thay đổi buộc xem lại phạm vi; không ghi “BW đã nghiệm thu” hay “có thể tắt nguồn cũ”.

<details>
<summary>Gợi ý đối chiếu sáu bài thực hành</summary>

**Bài1.** Grain là một dòng nhật ký current của một sourceSystem/client, ledger, company, fiscalYear, document và item trong S0; bảy trường khóa đều cần. R01 và R09 cùng ledger/company/year/document/item nhưng khác ERP1/100 với ERP2/200, không được gộp. Inventory cần nguồn, đường thu nhận, ADSO tiếp nhận/core, CompositeProvider, Query, consumer và chain liên quan. CP/Query không phải hai bản persist giao dịch riêng; ADSO và storage nguồn có vai trò lưu nhưng tính chất cụ thể cần evidence. Không suy extractor/delta từ tên nguồn.

**Bài2.** P0 có8 dòng/8 key; thiếu R04/R05, không có extra/copies/changed trên các key chung. VND1750000 và USD12500 vẫn đúng vì cặp ±300000 bù nhau. Tuổi P0 là35 phút, S0 là5 phút tại18:05. Giữ HOLD độ đầy đủ theo S0 và độ mới P0; live đến BW không làm lớp BW tự nạp đủ từ ERP. Giao chủ dữ liệu BW cùng chủ nguồn xác minh đường cung cấp tới cut; chủ báo cáo giữ nguyên bằng chứng route/refresh, không tự nới kết luận.

**Bài3.** Candidate20 dòng/10 key/10 bản sao dư; VND3500000, USD25000. Cổng bắt buộc: không có duplicate business key và population nhánh phải đúng theo manifest trước nghiệm thu; đồng thời payload và totals khớp expected. Hai technical ID không tạo hai tập giao dịch mới. DISTINCT trên cột trình bày có thể xóa hai giao dịch hợp lệ giống giá trị hoặc che thiết kế union chồng, không thay hợp đồng nguồn.

**Bài4.** S1 có11 dòng, VND1800000 và USD12500; VND tăng50000, USD net không đổi. So số học với S0 có một extra R13, hai changed key R01/R07, không missing/copies. Nhưng context khác cut nên không chứng nhận chúng như cùng ảnh. Frozen S0 cần nguồn/bằng chứng tái lập đúng S0; current S1 cần manifest/expected/điều kiện độ mới riêng. Nếu không dựng lại S0, ghi UNKNOWN cho yêu cầu S0, không chụp S1 rồi đổi nhãn.

**Bài5.** U_A có5 dòng, VND1000000, không có nhóm USD; U_B có3 dòng, USD12500, không có nhóm VND. Hàm totals của oracle biểu diễn nhóm vắng bằng0 để tính kiểm, không khẳng định consumer phải hiển thị ô0. I có VND1762345/USD155, sai payload của R06 do currency; không phải conversion. Toàn kho mười dòng có thể đúng dữ liệu nhưng vượt audience U_A vì chứa ERP1/C200 và ERP2/C100. Không dùng tổng toàn kho làm expected cho người đó.

**Bài6.** Chỉ ghi PASS các invariant của fixture S0/P1, chưa xác nhận landscape. Còn thiếu: source owner xác nhận tái lập/cut; chủ Query xác nhận runtime và biến; chủ bảo mật/consumer xác nhận identity/scope; chủ model import xác nhận copy job/cut/lỗi/readback riêng. Giữ HOLD vận hành, không giả bằng chứng. Thay nguồn/client/company, grain/currency role, ngày nghiệp vụ, route live/import hoặc retention/tái lập đều buộc xem lại phần hợp đồng liên quan. Một phiếu hoàn chỉnh không tự cấp quyền deploy, đổi lịch, ngừng nguồn hoặc publish.

</details>

## Câu hỏi tự kiểm tra

1. Một object có trong bản thiết kế nhưng chưa có bằng chứng runtime nên được ghi là “không tồn tại” hay UNVERIFIED? Vì sao?
2. Khi bỏ một lớp persist khỏi sơ đồ đề xuất, ngoài số lần lưu cần hỏi thêm những trách nhiệm dữ liệu nào có thể mất?
3. Vì sao Open ODS View là mô hình ảo nhưng vẫn có thể đọc dữ liệu từ một replica đã cũ?
4. Một request hoặc chain hoàn tất chứng minh được điều gì và chưa chứng minh được điều gì về sản phẩm báo cáo?
5. Vì sao phải đi xuôi từ nguồn sau khi đã truy ngược đủ dependency của một báo cáo?
6. Khi một nguồn ngoài không sẵn sàng, vì sao không được tự loại nhánh ấy rồi gọi phần dữ liệu còn lại là kết quả đầy đủ?
7. Chuyển báo cáo từ BW Query sang SQL view có còn là cùng dịch vụ đã nghiệm thu chỉ vì số tổng không đổi không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Ghi có bằng chứng thiết kế nhưng runtime UNVERIFIED. Thiếu quyền hoặc thiếu quan sát không chứng minh object không tồn tại; nhãn phải phản ánh đúng mức bằng chứng, tránh ghi một kết luận phủ định không kiểm được.

**Câu 2.** Kiểm ai giữ ảnh đã chốt, retention, khả năng tái lập/tái xử lý và trách nhiệm tách tải nguồn khỏi giờ đọc. Lớp chỉ đáng bỏ khi tác dụng đó không cần hoặc đã được thay thế có bằng chứng; ít bản sao hơn chưa đủ làm lý do xóa.

**Câu 3.** “Ảo” mô tả việc bản thân view không persist tập giao dịch riêng, không mô tả độ mới của storage dưới nó. Nếu nguồn của view là một bản replica, cut của replica vẫn giới hạn dữ liệu quan sát được, dù truy vấn view xảy ra ngay lúc xem báo cáo.

**Câu 4.** Nó cung cấp bằng chứng về kết quả xử lý của instance/bước trong phạm vi log và thời điểm đó. Nó chưa tự chứng minh population, payload, cut, Query version và audience đều đạt hợp đồng; P0 còn có thể thiếu cặp bù nhau mà net vẫn đúng.

**Câu 5.** Truy ngược cho biết đường đóng góp vào báo cáo đang xét; đi xuôi còn nhận ra consumer khác và lớp dùng chung ngoài nhiệm vụ. Nhờ đó đề xuất cho một báo cáo không vô tình được coi là quyền thay đổi hoặc ngừng phục vụ sản phẩm khác.

**Câu 6.** Nhánh vắng có thể làm kết quả không còn đủ population đã chốt, ngay cả khi các nhánh khác vẫn trả số. Cần ghi dependency, tác động, HOLD và owner theo hợp đồng; một khả năng kỹ thuật xử lý nguồn unavailable không phải phê duyệt bỏ dữ liệu.

**Câu 7.** Không. Tổng khớp ở một fixture không chứng minh route SQL giữ cùng filter, biến, currency, aggregation và ánh xạ quyền của BW Query; route mới phải có hợp đồng và bằng chứng nghiệm thu riêng trước khi được coi là dịch vụ tương đương.

</details>

## Checklist nghiệm thu

Checklist này dùng để rà soát **hồ sơ phạm vi**. Mục chưa có bằng chứng phải ghi UNVERIFIED/UNKNOWN cùng owner và điều kiện giữ HOLD, không đánh dấu đạt chỉ vì đã điền đủ bảng; tick đủ phần thiết kế cũng không thay phê duyệt phát hành SAP thật.

- [ ] Chốt sản phẩm và in/out scope bằng sourceSystem, client, ledger, company, fiscal year, loại dòng và ngày nghiệp vụ cụ thể.
- [ ] Viết grain cùng đủ bảy thành phần khóa; chứng minh R01/R09 không bị gộp dù cùng mã công ty/chứng từ.
- [ ] Ghi signed minor, scale và currency theo hợp đồng; giữ dòng âm, đảo và dòng 0, không đổi nhãn currency để giả quy đổi.
- [ ] Inventory nối nguồn tới consumer, phân biệt từng điểm persist với mô hình ảo và bản copy consumer; không cộng số dòng giữa các lớp.
- [ ] Mỗi ranh giới có owner và evidence reference/version/thời điểm; tách bằng chứng thiết kế khỏi runtime và dữ liệu thực đọc.
- [ ] Expected độc lập với target và cùng manifest/cut; nêu giới hạn hoặc UNKNOWN nếu chưa chứng minh được khả năng tái lập S0.
- [ ] Đối chiếu count, key missing/extra/copies, payload và nhóm company–currency trước khi dùng tổng tiền làm kiểm bổ sung.
- [ ] Chứng minh các ca bù nhau R04/R05, dòng 0 và union chồng scope bị phát hiện; không để total đúng che mất khóa hoặc bản sao dư.
- [ ] Tính tuổi từ cut được chứng minh tới thời điểm quan sát, ghi ngưỡng lab riêng; không lấy giờ refresh hoặc nhãn live thay tuổi dữ liệu.
- [ ] Tách nghiệm thu theo route, Query version và audience; đối chiếu expected U_A/U_B riêng, giữ nhánh import/SQL chưa kiểm ở UNVERIFIED.
- [ ] Ghi phụ thuộc chain/nguồn ngoài, retention và điều kiện phục hồi cần phê duyệt; xác định phần nào phải HOLD khi nguồn thiếu hoặc một bước chưa rõ kết quả.
- [ ] Bàn giao quyết định thiết kế, PASS fixture và trạng thái phát hành thành ba kết luận riêng; liệt kê thay đổi scope buộc xem lại và không tự tạo quyền deploy/ngừng nguồn.

## Ghi nhớ trước khi chuyển sang thiết kế chi tiết

Phạm vi BW/4HANA được xác định tốt khi có thể chỉ bằng chứng từ và metadata: **cái gì thuộc sản phẩm, bản sao nằm ở đâu, quy tắc chạy ở đâu, ảnh nào đã được kiểm và ai chịu trách nhiệm phần còn thiếu**. Đừng dùng tên công cụ, nhãn live hoặc tổng tiền đúng để thay các câu trả lời đó.

BW_SCOPE_01 cho thấy một cặp gốc/đảo thiếu có thể biến mất khỏi kho mà tổng ròng vẫn giữ nguyên. Đặt đúng ranh giới giúp tìm đúng đoạn cần kiểm; đối chiếu key/payload và context mới chứng minh được đoạn đó có đạt hợp đồng hay không. Mọi kết luận trong bài là kết luận thiết kế hoặc fixture trong bộ nhớ, chưa phải kết quả khảo sát, tích hợp hay nghiệm thu SAP thật.

## Tài liệu tham khảo

Các nguồn SAP chính thức được đối chiếu ngày **17/12/2026**. Chọn đúng release/support package, source type, modeling properties và route tiêu thụ của môi trường khi áp dụng. Tên object `ZL_`, các cut S0/S1, scope, persona, ngưỡng10 phút, schema và oracle là thiết kế tổng hợp của bài; không phải SAP Business Content, SLA hay dữ liệu đo từ một tenant.

1. [Describing How SAP BW/4HANA Supports Data Warehousing](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/describing-how-sap-bw-4hana-supports-data-warehousing_f641e3d4-4c02-40f8-a56e-8080a2371567): chức năng kho và công cụ theo lớp, không chứng minh capability của nguồn cụ thể.
2. [Describing InfoProviders](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/describing-infoproviders_d2a8fc08-15d3-4a64-bf9b-02edf06e0398): persistent/virtual, ADSO, Open ODS View và CompositeProvider.
3. [Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): modeling properties và sự khác nhau trong việc dùng các cấu trúc lưu trữ.
4. [Introducing the Enhanced Layered Scalable Architecture](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/introducing-the-enhanced-layered-scalable-architecture-lsa-_b2b6a2df-262c-459e-af01-a2b5d2238f51): cách đọc LSA/LSA++ theo ngữ cảnh, tránh chép danh sách object cũ thành kiến trúc mới.
5. [Supported Sources for Open ODS Views](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/aa957ea91b6143e6a9294b84d05456bc.html): các loại nguồn và ranh giới dữ liệu dưới mô hình ảo.
6. [Modeling Analytic Queries](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3281b40a1b8f409b9c72a0f980e14af2.html): Query trên InfoProvider và các yếu tố phân tích.
7. [SAP Analytics Cloud, BW Live Connection Support](https://help.sap.com/docs/SUPPORT_CONTENT/bwfe/3354605848.html): BW Query Interface/InA của đường live.
8. [Import Data Connection Overview Diagram](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/5339a2395ccd4befb047c625a15f8481.html): ranh giới kết nối import vào SAC.
9. [Suppress Read Access for Unavailable Sources Temporarily](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/8a84cb9d15e643cdb509faa457467115.html): dependency nguồn Open ODS View và ảnh hưởng tới truy vấn; bài không thực hiện thao tác đó.
10. [Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/7bd4313b38bea774e10000000a114084.html): quá trình và process variant trong ngữ cảnh điều phối chain.
